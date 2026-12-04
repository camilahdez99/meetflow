import { useCallback, useEffect, useState } from 'react'

import TaskTable from '../components/TaskTable'
import { api, type Notification, type Task } from '../lib/api'
import { formatDateTime } from '../lib/format'

export default function MyTasksPage() {
  const [tasks, setTasks] = useState<Task[]>([])
  const [notifications, setNotifications] = useState<Notification[]>([])
  const [error, setError] = useState<string | null>(null)

  const reload = useCallback(async () => {
    try {
      const [myTasks, myNotifications] = await Promise.all([api.myTasks(), api.notifications()])
      setTasks(myTasks)
      setNotifications(myNotifications)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Error cargando las tareas')
    }
  }, [])

  useEffect(() => {
    reload()
  }, [reload])

  return (
    <>
      <div className="page-header">
        <h2>Mis tareas</h2>
      </div>
      {error && <div className="error">{error}</div>}

      <div className="card">
        <h3>Asignadas a mí</h3>
        <TaskTable tasks={tasks} users={[]} onChanged={reload} readOnlyAssignee />
      </div>

      <div className="card">
        <h3>Notificaciones internas</h3>
        {notifications.length === 0 ? (
          <p className="muted">Sin notificaciones.</p>
        ) : (
          <ul className="clean">
            {notifications.map((notification) => (
              <li key={notification.id} className="row" style={{ justifyContent: 'space-between' }}>
                <span style={{ fontWeight: notification.read ? 400 : 600 }}>
                  {notification.message}
                  <div className="muted">{formatDateTime(notification.created_at)}</div>
                </span>
                {!notification.read && (
                  <button className="link" onClick={() => api.markRead(notification.id).then(reload)}>
                    Marcar leída
                  </button>
                )}
              </li>
            ))}
          </ul>
        )}
      </div>
    </>
  )
}
