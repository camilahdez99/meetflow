import { useCallback, useEffect, useRef, useState } from 'react'

interface Props {
  disabled?: boolean
  onFinish: (blob: Blob, filename: string) => Promise<void>
}

/** Captures the room microphone in the browser and hands the audio to the local backend. */
export default function Recorder({ disabled, onFinish }: Props) {
  const recorderRef = useRef<MediaRecorder | null>(null)
  const chunksRef = useRef<Blob[]>([])
  const timerRef = useRef<number | null>(null)
  const [recording, setRecording] = useState(false)
  const [seconds, setSeconds] = useState(0)
  const [error, setError] = useState<string | null>(null)
  const [uploading, setUploading] = useState(false)

  useEffect(
    () => () => {
      if (timerRef.current) window.clearInterval(timerRef.current)
      recorderRef.current?.stream.getTracks().forEach((track) => track.stop())
    },
    [],
  )

  const start = useCallback(async () => {
    setError(null)
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      const recorder = new MediaRecorder(stream)
      chunksRef.current = []
      recorder.ondataavailable = (event) => {
        if (event.data.size > 0) chunksRef.current.push(event.data)
      }
      recorder.onstop = async () => {
        stream.getTracks().forEach((track) => track.stop())
        const blob = new Blob(chunksRef.current, { type: 'audio/webm' })
        setUploading(true)
        try {
          await onFinish(blob, `reunion-${Date.now()}.webm`)
        } catch (err) {
          setError(err instanceof Error ? err.message : 'No fue posible enviar el audio')
        } finally {
          setUploading(false)
        }
      }
      recorder.start(1000)
      recorderRef.current = recorder
      setRecording(true)
      setSeconds(0)
      timerRef.current = window.setInterval(() => setSeconds((value) => value + 1), 1000)
    } catch {
      setError('No se pudo acceder al micrófono. Revise los permisos del navegador.')
    }
  }, [onFinish])

  const stop = useCallback(() => {
    recorderRef.current?.stop()
    recorderRef.current = null
    setRecording(false)
    if (timerRef.current) window.clearInterval(timerRef.current)
  }, [])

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
              Detener y procesar
            </button>
          </>
        ) : (
          <button type="button" onClick={start} disabled={disabled || uploading}>
            {uploading ? 'Enviando audio…' : 'Grabar reunión'}
          </button>
        )}
        <span className="muted">El audio se procesa en el servidor interno; no sale de la red.</span>
      </div>
    </div>
  )
}
