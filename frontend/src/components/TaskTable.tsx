import { useState } from 'react'

import { api, type Task, type TaskStatus, type User } from '../lib/api'
import { formatDate, isOverdue, taskStatusLabel } from '../lib/format'

const STATUSES: TaskStatus[] = ['pending', 'in_progress', 'done', 'blocked', 'cancelled']

interface Props {
  tasks: Task[]
  users: User[]
  onChanged: () => void | Promise<void>
  meetingId?: string
  allowCreate?: boolean
  readOnlyAssignee?: boolean
}

export default function TaskTable({
  tasks,
  users,
  onChanged,
  meetingId,
  allowCreate = false,
  readOnlyAssignee = false,
}: Props) {
  const [title, setTitle] = useState('')
  const [assigneeId, setAssigneeId] = useState('')
  const [dueDate, setDueDate] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  const run = async (action: () => Promise<unknown>) => {
    setBusy(true)
    setError(null)
    try {
      await action()
      await onChanged()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Ocurrió un error')
    } finally {
      setBusy(false)
    }
  }

  const createTask = () =>
    run(async () => {
      await api.createTask({
        title: title.trim(),
        assignee_id: assigneeId || null,
        due_date: dueDate ? new Date(`${dueDate}T23:59:00`).toISOString() : null,
        meeting_id: meetingId ?? null,
      })
      setTitle('')
      setAssigneeId('')
      setDueDate('')
    })

  return (
    <>
      {error && <div className="error">{error}</div>}
      {tasks.length === 0 ? (
        <p className="muted">No hay tareas registradas.</p>
      ) : (
        <table>
          <thead>
            <tr>
              <th>Tarea</th>
              <th>Responsable</th>
              <th>Vence</th>
              <th>Estado</th>
              <th>Origen</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {tasks.map((task) => (
              <tr key={task.id}>
                <td>
                  <strong>{task.title}</strong>
                  {task.description && <div className="muted">{task.description}</div>}
                </td>
                <td>
                  {readOnlyAssignee ? (
                    (task.assignee?.full_name ?? 'Sin asignar')
                  ) : (
                    <select
                      value={task.assignee_id ?? ''}
                      disabled={busy}
                      onChange={(event) =>
                        run(() => api.updateTask(task.id, { assignee_id: event.target.value || null }))
                      }
                    >
                      <option value="">Sin asignar</option>
                      {users.map((user) => (
                        <option key={user.id} value={user.id}>
                          {user.full_name}
                        </option>
                      ))}
                    </select>
                  )}
                </td>
                <td>
                  {isOverdue(task.due_date, task.status) ? (
                    <span className="badge danger">{formatDate(task.due_date)}</span>
                  ) : (
                    formatDate(task.due_date)
                  )}
                </td>
                <td>
                  <select
                    value={task.status}
                    disabled={busy}
                    onChange={(event) => run(() => api.updateTask(task.id, { status: event.target.value }))}
                  >
                    {STATUSES.map((status) => (
                      <option key={status} value={status}>
                        {taskStatusLabel[status]}
                      </option>
                    ))}
                  </select>
                </td>
                <td>
                  <span className={`badge ${task.auto_generated ? 'info' : ''}`}>
                    {task.auto_generated ? 'IA' : 'Manual'}
                  </span>
                </td>
                <td>
                  <button
                    className="link"
                    disabled={busy}
                    onClick={() => {
                      if (confirm('¿Eliminar la tarea?')) run(() => api.deleteTask(task.id))
                    }}
                  >
                    Eliminar
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}

      {allowCreate && (
        <div className="row" style={{ marginTop: 14 }}>
          <input
            placeholder="Nueva tarea…"
            value={title}
            onChange={(event) => setTitle(event.target.value)}
            style={{ flex: 1, minWidth: 220 }}
          />
          <select value={assigneeId} onChange={(e) => setAssigneeId(e.target.value)} style={{ width: 200 }}>
            <option value="">Sin asignar</option>
            {users.map((user) => (
              <option key={user.id} value={user.id}>
                {user.full_name}
              </option>
            ))}
          </select>
          <input
            type="date"
            value={dueDate}
            onChange={(event) => setDueDate(event.target.value)}
            style={{ width: 170 }}
          />
          <button disabled={busy || !title.trim()} onClick={createTask}>
            Agregar
          </button>
        </div>
      )}
    </>
  )
}
