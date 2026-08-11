import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'

import { api, type User } from '../lib/api'
import { toLocalInputValue } from '../lib/format'

interface DraftAgendaItem {
  title: string
  details: string
  duration_minutes: number
}

export default function NewMeetingPage() {
  const navigate = useNavigate()
  const [users, setUsers] = useState<User[]>([])
  const [title, setTitle] = useState('')
  const [description, setDescription] = useState('')
  const [scheduledAt, setScheduledAt] = useState(toLocalInputValue(new Date()))
  const [location, setLocation] = useState('')
  const [participantIds, setParticipantIds] = useState<string[]>([])
  const [agenda, setAgenda] = useState<DraftAgendaItem[]>([{ title: '', details: '', duration_minutes: 10 }])
  const [error, setError] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    api
      .listUsers()
      .then(setUsers)
      .catch((err) => setError(err.message))
  }, [])

  const updateAgenda = (index: number, patch: Partial<DraftAgendaItem>) =>
    setAgenda((items) => items.map((item, i) => (i === index ? { ...item, ...patch } : item)))

  const toggleParticipant = (id: string) =>
    setParticipantIds((ids) => (ids.includes(id) ? ids.filter((value) => value !== id) : [...ids, id]))

  const onSubmit = async (event: React.FormEvent) => {
    event.preventDefault()
    setSaving(true)
    setError(null)
    try {
      const meeting = await api.createMeeting({
        title,
        description: description || null,
        scheduled_at: new Date(scheduledAt).toISOString(),
        location: location || null,
        participant_ids: participantIds,
        agenda_items: agenda
          .filter((item) => item.title.trim())
          .map((item) => ({
            title: item.title.trim(),
            details: item.details || null,
            duration_minutes: item.duration_minutes,
          })),
      })
      navigate(`/reuniones/${meeting.id}`)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'No fue posible crear la reunión')
    } finally {
      setSaving(false)
    }
  }

  const totalMinutes = agenda.reduce((sum, item) => sum + (item.title.trim() ? item.duration_minutes : 0), 0)

  return (
    <form onSubmit={onSubmit}>
      <div className="page-header">
        <h2>Nueva reunión</h2>
        <div className="row">
          <button type="button" className="secondary" onClick={() => navigate('/reuniones')}>
            Cancelar
          </button>
          <button type="submit" disabled={saving || !title.trim()}>
            {saving ? 'Guardando…' : 'Crear reunión'}
          </button>
        </div>
      </div>

      {error && <div className="error">{error}</div>}

      <div className="grid two">
        <div className="card">
          <h3>Datos generales</h3>
          <div className="field">
            <label htmlFor="title">Título</label>
            <input id="title" value={title} onChange={(e) => setTitle(e.target.value)} required />
          </div>
          <div className="field">
            <label htmlFor="scheduled">Fecha y hora</label>
            <input
              id="scheduled"
              type="datetime-local"
              value={scheduledAt}
              onChange={(e) => setScheduledAt(e.target.value)}
              required
            />
          </div>
          <div className="field">
            <label htmlFor="location">Lugar</label>
            <input
              id="location"
              value={location}
              onChange={(e) => setLocation(e.target.value)}
              placeholder="Sala de juntas"
            />
          </div>
          <div className="field">
            <label htmlFor="description">Objetivo</label>
            <textarea id="description" value={description} onChange={(e) => setDescription(e.target.value)} />
          </div>
        </div>

        <div className="card">
          <h3>Participantes</h3>
          {users.length === 0 && <p className="muted">No hay usuarios registrados.</p>}
          <ul className="clean">
            {users.map((user) => (
              <li key={user.id}>
                <label style={{ display: 'flex', gap: 8, alignItems: 'center', fontWeight: 400 }}>
                  <input
                    type="checkbox"
                    style={{ width: 'auto' }}
                    checked={participantIds.includes(user.id)}
                    onChange={() => toggleParticipant(user.id)}
                  />
                  <span style={{ color: 'var(--text)' }}>
                    {user.full_name} <span className="muted">· {user.email}</span>
                  </span>
                </label>
              </li>
            ))}
          </ul>
        </div>
      </div>

      <div className="card">
        <h3>Cronograma de la reunión ({totalMinutes} min)</h3>
        {agenda.map((item, index) => (
          <div className="grid two" key={index} style={{ marginBottom: 12 }}>
            <div>
              <div className="field">
                <label>Punto {index + 1}</label>
                <input
                  value={item.title}
                  onChange={(e) => updateAgenda(index, { title: e.target.value })}
                  placeholder="Tema a tratar"
                />
              </div>
              <div className="row">
                <div style={{ width: 140 }}>
                  <label>Duración (min)</label>
                  <input
                    type="number"
                    min={1}
                    value={item.duration_minutes}
                    onChange={(e) => updateAgenda(index, { duration_minutes: Number(e.target.value) })}
                  />
                </div>
                <button
                  type="button"
                  className="secondary"
                  style={{ marginTop: 18 }}
                  onClick={() => setAgenda((items) => items.filter((_, i) => i !== index))}
                >
                  Quitar
                </button>
              </div>
            </div>
            <div className="field">
              <label>Detalle</label>
              <textarea
                value={item.details}
                onChange={(e) => updateAgenda(index, { details: e.target.value })}
              />
            </div>
          </div>
        ))}
        <button
          type="button"
          className="secondary"
          onClick={() => setAgenda((items) => [...items, { title: '', details: '', duration_minutes: 10 }])}
        >
          Agregar punto
        </button>
      </div>
    </form>
  )
}
