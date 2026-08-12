import { useCallback, useEffect, useRef, useState } from 'react'

interface Props {
  meetingId: string
  onFinal: (transcript: string) => void | Promise<void>
  disabled?: boolean
}

const TARGET_RATE = 16000

/** Baja un bloque Float32 al ritmo de destino y lo convierte a PCM int16. */
function downsampleToInt16(input: Float32Array, inputRate: number): Int16Array {
  if (inputRate <= TARGET_RATE) {
    const out = new Int16Array(input.length)
    for (let i = 0; i < input.length; i++) {
      const s = Math.max(-1, Math.min(1, input[i]))
      out[i] = s < 0 ? s * 0x8000 : s * 0x7fff
    }
    return out
  }
  const ratio = inputRate / TARGET_RATE
  const outLength = Math.floor(input.length / ratio)
  const out = new Int16Array(outLength)
  for (let i = 0; i < outLength; i++) {
    const start = Math.floor(i * ratio)
    const end = Math.min(Math.floor((i + 1) * ratio), input.length)
    let sum = 0
    let count = 0
    for (let j = start; j < end; j++) {
      sum += input[j]
      count++
    }
    const s = Math.max(-1, Math.min(1, count ? sum / count : 0))
    out[i] = s < 0 ? s * 0x8000 : s * 0x7fff
  }
  return out
}

export default function LiveRecorder({ meetingId, onFinal, disabled }: Props) {
  const [recording, setRecording] = useState(false)
  const [connecting, setConnecting] = useState(false)
  const [seconds, setSeconds] = useState(0)
  const [liveText, setLiveText] = useState('')
  const [error, setError] = useState<string | null>(null)

  const wsRef = useRef<WebSocket | null>(null)
  const ctxRef = useRef<AudioContext | null>(null)
  const procRef = useRef<ScriptProcessorNode | null>(null)
  const streamRef = useRef<MediaStream | null>(null)
  const timerRef = useRef<number | null>(null)

  const cleanup = useCallback(() => {
    if (timerRef.current) window.clearInterval(timerRef.current)
    timerRef.current = null
    procRef.current?.disconnect()
    procRef.current = null
    ctxRef.current?.close().catch(() => {})
    ctxRef.current = null
    streamRef.current?.getTracks().forEach((track) => track.stop())
    streamRef.current = null
  }, [])

  useEffect(() => cleanup, [cleanup])

  const start = useCallback(async () => {
    setError(null)
    setLiveText('')
    setConnecting(true)
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      streamRef.current = stream

      const proto = window.location.protocol === 'https:' ? 'wss' : 'ws'
      const ws = new WebSocket(`${proto}://${window.location.host}/api/meetings/${meetingId}/stream`)
      ws.binaryType = 'arraybuffer'
      wsRef.current = ws

      ws.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data)
          if (data.type === 'partial' || data.type === 'final') setLiveText(data.text)
          if (data.type === 'final') {
            void onFinal(data.text ?? '')
          }
          if (data.type === 'error') setError(data.message ?? 'Error en el servidor')
        } catch {
          /* ignora mensajes no-JSON */
        }
      }
      ws.onerror = () => setError('No se pudo conectar con el servidor de transcripción.')

      await new Promise<void>((resolve, reject) => {
        ws.onopen = () => resolve()
        window.setTimeout(() => reject(new Error('timeout')), 6000)
      })

      const ctx = new AudioContext()
      ctxRef.current = ctx
      const source = ctx.createMediaStreamSource(stream)
      const processor = ctx.createScriptProcessor(4096, 1, 1)
      procRef.current = processor
      processor.onaudioprocess = (event) => {
        if (ws.readyState !== WebSocket.OPEN) return
        const pcm = downsampleToInt16(event.inputBuffer.getChannelData(0), ctx.sampleRate)
        ws.send(pcm.buffer)
      }
      const mute = ctx.createGain()
      mute.gain.value = 0
      source.connect(processor)
      processor.connect(mute)
      mute.connect(ctx.destination)

      setRecording(true)
      setSeconds(0)
      timerRef.current = window.setInterval(() => setSeconds((v) => v + 1), 1000)
    } catch (err) {
      cleanup()
      setError(
        err instanceof Error && err.name === 'NotAllowedError'
          ? 'No se pudo acceder al micrófono. Revise los permisos del navegador.'
          : 'No fue posible iniciar la grabación en vivo.',
      )
    } finally {
      setConnecting(false)
    }
  }, [meetingId, onFinal, cleanup])

  const stop = useCallback(() => {
    const ws = wsRef.current
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(JSON.stringify({ action: 'stop' }))
    }
    cleanup()
    setRecording(false)
  }, [cleanup])

  const clock = `${String(Math.floor(seconds / 60)).padStart(2, '0')}:${String(seconds % 60).padStart(2, '0')}`

  return (
    <div>
      {error && <div className="error">{error}</div>}
      <div className="recorder">
        {recording ? (
          <>
            <span className="recording-dot" />
            <strong>{clock}</strong>
            <button type="button" className="danger" onClick={stop}>
              Detener grabación
            </button>
          </>
        ) : (
          <button type="button" onClick={start} disabled={disabled || connecting}>
            {connecting ? 'Conectando…' : 'Grabar y transcribir en vivo'}
          </button>
        )}
        <span className="muted">La transcripción se genera en el servidor interno; el audio no sale de la red.</span>
      </div>
      {(recording || liveText) && (
        <div className="transcript" style={{ marginTop: 12 }}>
          {liveText || <span className="muted">Escuchando… el texto aparecerá aquí en unos segundos.</span>}
        </div>
      )}
    </div>
  )
}
