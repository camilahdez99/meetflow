import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'

import { api, type Dashboard } from '../lib/api'
import { formatDate } from '../lib/format'

function Kpi({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="card kpi-card">
      <div className="value">{value}</div>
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
  const [data, setData] = useState<Dashboard | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    api
      .dashboard()
      .then(setData)
      .catch((err) => setError(err.message))
  }, [])

  if (error) return <div className="error">{error}</div>
  if (!data) return <p>Cargando dashboard…</p>

  return (
    <>
      <div className="page-header">
        <h2>Dashboard de cumplimiento</h2>
        <Link to="/reuniones/nueva">
          <button>Nueva reunión</button>
        </Link>
      </div>

      <div className="grid kpi">
        <Kpi label="Reuniones registradas" value={data.total_meetings} />
        <Kpi label="Tareas totales" value={data.total_tasks} />
        <Kpi label="Tareas completadas" value={data.done_tasks} />
        <Kpi label="Tareas vencidas" value={data.overdue_tasks} />
        <Kpi label="Cumplimiento global" value={`${data.completion_rate}%`} />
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
