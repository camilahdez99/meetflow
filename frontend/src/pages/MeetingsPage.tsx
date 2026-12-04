import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'

import { api, type MeetingSummary } from '../lib/api'
import { formatDateTime, meetingStatusLabel } from '../lib/format'

const statusClass: Record<string, string> = {
  scheduled: 'info',
  in_progress: 'warning',
  processing: 'warning',
  completed: 'success',
  failed: 'danger',
}

export default function MeetingsPage() {
  const [meetings, setMeetings] = useState<MeetingSummary[]>([])
  const [search, setSearch] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  const [busyId, setBusyId] = useState<string | null>(null)

  const load = useCallback(() => {
    setLoading(true)
    api
      .listMeetings(search || undefined)
      .then(setMeetings)
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false))
  }, [search])

  useEffect(() => {
    const timer = setTimeout(load, 250)
    return () => clearTimeout(timer)
  }, [load])

  const remove = async (id: string, title: string) => {
    if (!confirm(`¿Eliminar la reunión «${title}» y todo su contenido (transcripción y tareas)?`)) return
    setBusyId(id)
    setError(null)
    try {
      await api.deleteMeeting(id)
      load()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'No fue posible eliminar la reunión')
    } finally {
      setBusyId(null)
    }
  }

  return (
    <>
      <div className="page-header">
        <h2>Historial de reuniones</h2>
        <div className="row">
          <input
            placeholder="Buscar por título…"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            style={{ width: 240 }}
          />
          <Link to="/reuniones/nueva">
            <button>Nueva reunión</button>
          </Link>
        </div>
      </div>

      {error && <div className="error">{error}</div>}

      <div className="card">
        {loading ? (
          <p className="muted">Cargando…</p>
        ) : meetings.length === 0 ? (
          <p className="muted">No hay reuniones registradas todavía.</p>
        ) : (
          <table>
            <thead>
              <tr>
                <th>Reunión</th>
                <th>Fecha y hora</th>
                <th>Lugar</th>
                <th>Estado</th>
                <th>Tareas</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {meetings.map((meeting) => (
                <tr key={meeting.id}>
                  <td>
                    <Link to={`/reuniones/${meeting.id}`}>{meeting.title}</Link>
                  </td>
                  <td>{formatDateTime(meeting.scheduled_at)}</td>
                  <td>{meeting.location ?? '—'}</td>
                  <td>
                    <span className={`badge ${statusClass[meeting.status] ?? ''}`}>
                      {meetingStatusLabel[meeting.status]}
                    </span>
                  </td>
                  <td>{meeting.task_count}</td>
                  <td>
                    <button
                      className="link"
                      style={{ color: 'var(--danger)' }}
                      disabled={busyId === meeting.id}
                      onClick={() => remove(meeting.id, meeting.title)}
                    >
                      Eliminar
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </>
  )
}
