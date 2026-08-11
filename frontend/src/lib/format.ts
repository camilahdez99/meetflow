import type { MeetingStatus, TaskStatus } from './api'

const dateFormatter = new Intl.DateTimeFormat('es-CO', {
  dateStyle: 'medium',
  timeStyle: 'short',
})

const dayFormatter = new Intl.DateTimeFormat('es-CO', { dateStyle: 'medium' })

export const formatDateTime = (value: string | null) => (value ? dateFormatter.format(new Date(value)) : '—')
export const formatDate = (value: string | null) => (value ? dayFormatter.format(new Date(value)) : '—')

export const meetingStatusLabel: Record<MeetingStatus, string> = {
  scheduled: 'Programada',
  in_progress: 'En curso',
  processing: 'Procesando',
  completed: 'Completada',
  failed: 'Con error',
}

export const taskStatusLabel: Record<TaskStatus, string> = {
  pending: 'Pendiente',
  in_progress: 'En progreso',
  done: 'Completada',
  blocked: 'Bloqueada',
  cancelled: 'Cancelada',
}

export const isOverdue = (dueDate: string | null, status: TaskStatus) =>
  Boolean(dueDate) && status !== 'done' && status !== 'cancelled' && new Date(dueDate!) < new Date()

export const toLocalInputValue = (date: Date) => {
  const offset = date.getTimezoneOffset() * 60000
  return new Date(date.getTime() - offset).toISOString().slice(0, 16)
}
