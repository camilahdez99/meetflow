import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'

import { api, type Dashboard } from '../lib/api'
import { useAuth } from '../lib/auth'
import { formatDate } from '../lib/format'

function greeting(): string {
  const h = new Date().getHours()
  if (h < 12) return 'Buenos días'
  if (h < 19) return 'Buenas tardes'
  return 'Buenas noches'
}

function Kpi({ label, value, accent }: { label: string; value: string | number; accent?: string }) {
  return (
    <div className="card kpi-card">
      <div className="value" style={accent ? { color: accent } : undefined}>
        {value}
      </div>
      <div className="label">{label}</div>
    </div>
  )
}

function Progress({ value }: { value: number }) {
  return (
    <div className="row">
      <div className="progress">
        <span style={{ width: `${Math.min(value, 100)}%` }} />
      </div>
      <span className="muted">{value}%</span>
    </div>
  )
}

export default function DashboardPage() {
  const { user } = useAuth()
  const [data, setData] = useState<Dashboard | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    api
      .dashboard()
      .then(setData)
      .catch((err) => setError(err.message))
  }, [])

  const firstName = user?.full_name?.split(' ')[0] ?? ''

  return (
    <>
      <section className="hero">
        <div className="hero-text">
          <span className="hero-eyebrow">MeetFlow · Gestión interna de reuniones</span>
          <h1>
            {greeting()}
            {firstName ? `, ${firstName}` : ''} 👋
          </h1>
          <p>
            Graba o sube el audio de tus reuniones y obtén transcripción, resumen y tareas
            asignadas automáticamente — todo procesado localmente en tu red.
          </p>
          <div className="hero-actions">
            <Link to="/reuniones/nueva">
              <button>+ Nueva reunión</button>
            </Link>
            <Link to="/reuniones">
              <button className="secondary">Ver reuniones</button>
            </Link>
          </div>
        </div>
      </section>

      {error && <div className="error">{error}</div>}
      {!data ? (
        <p>Cargando dashboard…</p>
      ) : (
        <DashboardBody data={data} />
      )}
    </>
  )
}

function DashboardBody({ data }: { data: Dashboard }) {
  return (
    <>
      <div className="grid kpi">
        <Kpi label="Reuniones registradas" value={data.total_meetings} accent="var(--primary)" />
        <Kpi label="Tareas totales" value={data.total_tasks} />
        <Kpi label="Tareas completadas" value={data.done_tasks} accent="var(--success)" />
        <Kpi label="Tareas vencidas" value={data.overdue_tasks} accent={data.overdue_tasks > 0 ? 'var(--danger)' : undefined} />
        <Kpi label="Cumplimiento global" value={`${data.completion_rate}%`} accent="var(--primary)" />
      </div>

      <div className="grid two">
        <div className="card">
          <h3>Cumplimiento por integrante</h3>
          {data.by_member.length === 0 ? (
            <p className="muted">Aún no hay integrantes con tareas.</p>
          ) : (
            <table>
              <thead>
                <tr>
                  <th>Integrante</th>
                  <th>Tareas</th>
                  <th>Vencidas</th>
                  <th>Cumplimiento</th>
                </tr>
              </thead>
              <tbody>
                {data.by_member.map((member) => (
                  <tr key={member.user_id}>
                    <td>{member.full_name}</td>
                    <td>
                      {member.done}/{member.total}
                    </td>
                    <td>
                      {member.overdue > 0 ? (
                        <span className="badge danger">{member.overdue}</span>
                      ) : (
                        <span className="muted">0</span>
                      )}
                    </td>
                    <td>
                      <Progress value={member.completion_rate} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>

        <div className="card">
          <h3>Cumplimiento por reunión</h3>
          {data.by_meeting.length === 0 ? (
            <p className="muted">Aún no hay reuniones registradas.</p>
          ) : (
            <table>
              <thead>
                <tr>
                  <th>Reunión</th>
                  <th>Fecha</th>
                  <th>Tareas</th>
                  <th>Cumplimiento</th>
                </tr>
              </thead>
              <tbody>
                {data.by_meeting.map((meeting) => (
                  <tr key={meeting.meeting_id}>
                    <td>
                      <Link to={`/reuniones/${meeting.meeting_id}`}>{meeting.title}</Link>
                    </td>
                    <td>{formatDate(meeting.scheduled_at)}</td>
                    <td>
                      {meeting.done}/{meeting.total}
                    </td>
                    <td>
                      <Progress value={meeting.completion_rate} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </div>
    </>
  )
}
