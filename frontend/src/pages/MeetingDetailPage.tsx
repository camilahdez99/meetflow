import { useCallback, useEffect, useRef, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'

import LiveRecorder from '../components/LiveRecorder'
import TaskTable from '../components/TaskTable'
import { api, type Meeting, type User } from '../lib/api'
import { useAuth } from '../lib/auth'
import { formatDateTime, meetingStatusLabel } from '../lib/format'

export default function MeetingDetailPage() {
  const { id = '' } = useParams()
  const navigate = useNavigate()
  const { user } = useAuth()
  const [meeting, setMeeting] = useState<Meeting | null>(null)
  const [users, setUsers] = useState<User[]>([])
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const [manualTranscript, setManualTranscript] = useState('')
  const [editingTranscript, setEditingTranscript] = useState(false)
  const [transcriptDraft, setTranscriptDraft] = useState('')
  const [busy, setBusy] = useState(false)
  const fileInputRef = useRef<HTMLInputElement>(null)

  const reload = useCallback(async () => {
    try {
      setMeeting(await api.getMeeting(id))
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Error cargando la reunión')
    }
  }, [id])

  useEffect(() => {
    reload()
    api.listUsers().then(setUsers).catch(console.error)
  }, [reload])

  useEffect(() => {
    if (meeting?.status !== 'processing') return
    const timer = window.setInterval(reload, 5000)
    return () => window.clearInterval(timer)
  }, [meeting?.status, reload])

  if (error) return <div className="error">{error}</div>
  if (!meeting) return <p>Cargando reunión…</p>

  const isAdmin = user?.role === 'admin'

  const guard = async (action: () => Promise<unknown>, message?: string) => {
    setBusy(true)
    setError(null)
    setNotice(null)
    try {
      await action()
      if (message) setNotice(message)
      await reload()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Ocurrió un error')
    } finally {
      setBusy(false)
    }
  }

  const onLiveFinal = async () => {
    await reload()
    setNotice('Transcripción en vivo lista. Genera el resumen y las tareas cuando quieras.')
  }

  return (
    <>
      <div className="page-header">
        <div>
          <h2>{meeting.title}</h2>
          <div className="muted">
            {formatDateTime(meeting.scheduled_at)} · {meeting.location ?? 'Sin lugar'} ·{' '}
            <span className="badge">{meetingStatusLabel[meeting.status]}</span>
          </div>
        </div>
        <div className="row">
          {(meeting.transcript || meeting.summary) && (
            <button
              className="secondary"
              disabled={busy}
              onClick={() =>
                guard(() => api.downloadMeetingPdf(meeting.id, `acta-${meeting.title}.pdf`), 'PDF descargado')
              }
            >
              Descargar PDF
            </button>
          )}
          {meeting.status !== 'completed' && (
            <button
              className="secondary"
              disabled={busy}
              onClick={() => guard(() => api.updateMeeting(meeting.id, { status: 'in_progress' }), 'Reunión iniciada')}
            >
              Marcar en curso
            </button>
          )}
          {isAdmin && (
            <button
              className="danger"
              disabled={busy}
              onClick={async () => {
                if (!confirm('¿Eliminar esta reunión y su historial?')) return
                await api.deleteMeeting(meeting.id)
                navigate('/reuniones')
              }}
            >
              Eliminar
            </button>
          )}
        </div>
      </div>

      {notice && <div className="notice">{notice}</div>}
      {meeting.processing_error && <div className="error">Error de procesamiento: {meeting.processing_error}</div>}

      <div className="grid two">
        <div className="card">
          <h3>Cronograma</h3>
          {meeting.agenda_items.length === 0 ? (
            <p className="muted">Sin puntos de agenda.</p>
          ) : (
            <ul className="clean">
              {meeting.agenda_items.map((item) => (
                <li key={item.id}>
                  <label style={{ display: 'flex', gap: 8, alignItems: 'flex-start', fontWeight: 400 }}>
                    <input
                      type="checkbox"
                      style={{ width: 'auto', marginTop: 4 }}
                      checked={item.covered}
                      onChange={(event) =>
                        guard(() => api.updateAgendaItem(meeting.id, item.id, { covered: event.target.checked }))
                      }
                    />
                    <span style={{ color: 'var(--text)' }}>
                      <strong>{item.title}</strong> <span className="muted">· {item.duration_minutes} min</span>
                      {item.details && <div className="muted">{item.details}</div>}
                      {item.notes && <div className="muted">Nota IA: {item.notes}</div>}
                    </span>
                  </label>
                </li>
              ))}
            </ul>
          )}
        </div>

        <div className="card">
          <h3>Participantes</h3>
          {meeting.participants.length === 0 ? (
            <p className="muted">Sin participantes asignados.</p>
          ) : (
            <ul className="clean">
              {meeting.participants.map((participant) => (
                <li key={participant.id}>
                  <strong>{participant.user.full_name}</strong>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>

      <div className="card">
        <h3>Captura de la reunión</h3>
        <LiveRecorder meetingId={meeting.id} onFinal={onLiveFinal} disabled={busy} />
        <div className="muted" style={{ margin: '16px 0 6px' }}>
          ¿Ya tienes un audio grabado? Súbelo y se transcribe en el servidor:
        </div>
        <div className="row">
          <input
            ref={fileInputRef}
            type="file"
            accept="audio/*,video/mp4"
            style={{ width: 320 }}
            onChange={(event) => {
              const file = event.target.files?.[0]
              if (file) guard(() => api.uploadAudio(meeting.id, file, file.name), 'Audio en proceso')
            }}
          />
          {meeting.has_audio && isAdmin && (
            <button
              className="secondary"
              disabled={busy}
              onClick={() => guard(() => api.reprocess(meeting.id), 'Reprocesando el audio')}
            >
              Reprocesar audio
            </button>
          )}
          {meeting.has_audio && isAdmin && (
            <button
              className="secondary"
              disabled={busy}
              onClick={() => {
                if (confirm('¿Eliminar la grabación? El acta y las tareas se conservan.')) {
                  guard(() => api.deleteAudio(meeting.id), 'Grabación eliminada del servidor')
                }
              }}
            >
              Borrar grabación
            </button>
          )}
        </div>
      </div>

      <div className="grid two">
        <div className="card">
          <h3>Transcripción</h3>
          {editingTranscript ? (
            <>
              <textarea
                value={transcriptDraft}
                onChange={(event) => setTranscriptDraft(event.target.value)}
                style={{ minHeight: 220 }}
                placeholder="Corrija aquí la transcripción…"
              />
              <div className="row" style={{ marginTop: 8 }}>
                <button
                  disabled={busy || !transcriptDraft.trim()}
                  onClick={async () => {
                    await guard(() => api.setTranscript(meeting.id, transcriptDraft), 'Transcripción actualizada')
                    setEditingTranscript(false)
                  }}
                >
                  Guardar cambios
                </button>
                <button className="secondary" disabled={busy} onClick={() => setEditingTranscript(false)}>
                  Cancelar
                </button>
              </div>
            </>
          ) : meeting.transcript ? (
            <>
              <div className="transcript">{meeting.transcript}</div>
              <div className="row" style={{ marginTop: 10 }}>
                <button
                  disabled={busy}
                  onClick={() => guard(() => api.analyze(meeting.id), 'Resumen y tareas generados')}
                >
                  {busy ? 'Procesando…' : 'Generar resumen y tareas'}
                </button>
                <button
                  className="secondary"
                  disabled={busy}
                  onClick={() => {
                    setTranscriptDraft(meeting.transcript ?? '')
                    setEditingTranscript(true)
                  }}
                >
                  Editar transcripción
                </button>
              </div>
            </>
          ) : (
            <>
              <p className="muted">
                Aún no hay transcripción. Grabe la reunión, suba un audio o pegue el texto manualmente.
              </p>
              <textarea
                value={manualTranscript}
                onChange={(event) => setManualTranscript(event.target.value)}
                placeholder="Pegue aquí la transcripción…"
              />
              <button
                style={{ marginTop: 8 }}
                disabled={busy || !manualTranscript.trim()}
                onClick={() => guard(() => api.setTranscript(meeting.id, manualTranscript), 'Transcripción guardada')}
              >
                Guardar transcripción
              </button>
            </>
          )}
        </div>

        <div className="card">
          <h3>Resumen y decisiones</h3>
          {meeting.summary ? (
            <>
              <p style={{ whiteSpace: 'pre-wrap' }}>{meeting.summary}</p>
              {meeting.decisions && (
                <>
                  <h3 style={{ marginTop: 16 }}>Decisiones</h3>
                  <ul className="clean">
                    {meeting.decisions
                      .split('\n')
                      .filter(Boolean)
                      .map((decision, index) => (
                        <li key={index}>{decision}</li>
                      ))}
                  </ul>
                </>
              )}
            </>
          ) : (
            <p className="muted">El resumen se genera con el modelo local una vez exista la transcripción.</p>
          )}
        </div>
      </div>

      <div className="card">
        <h3>Tareas de la reunión</h3>
        <TaskTable tasks={meeting.tasks} users={users} onChanged={reload} meetingId={meeting.id} allowCreate />
      </div>
    </>
  )
}
