export type Role = 'admin' | 'member'
export type MeetingStatus = 'scheduled' | 'in_progress' | 'processing' | 'completed' | 'failed'
export type TaskStatus = 'pending' | 'in_progress' | 'done' | 'blocked' | 'cancelled'

export interface User {
  id: string
  email: string
  full_name: string
  role: Role
  is_active: boolean
}

export interface AgendaItem {
  id: string
  title: string
  details: string | null
  duration_minutes: number
  position: number
  covered: boolean
  notes: string | null
}

export interface Participant {
  id: string
  user_id: string
  attended: boolean
  summary: string | null
  user: User
}

export interface Task {
  id: string
  meeting_id: string | null
  title: string
  description: string | null
  assignee_id: string | null
  assignee: User | null
  status: TaskStatus
  auto_generated: boolean
  created_at: string
  completed_at: string | null
}

export interface MeetingSummary {
  id: string
  title: string
  scheduled_at: string
  location: string | null
  status: MeetingStatus
  task_count: number
}

export interface Meeting extends MeetingSummary {
  description: string | null
  created_at: string
  processed_at: string | null
  processing_error: string | null
  transcript: string | null
  summary: string | null
  decisions: string | null
  has_audio: boolean
  agenda_items: AgendaItem[]
  participants: Participant[]
  tasks: Task[]
}

export interface Notification {
  id: string
  message: string
  task_id: string | null
  meeting_id: string | null
  read: boolean
  created_at: string
}

export interface Dashboard {
  total_meetings: number
  total_tasks: number
  done_tasks: number
  completion_rate: number
  by_member: {
    user_id: string
    full_name: string
    total: number
    done: number
    pending: number
    completion_rate: number
  }[]
  by_meeting: {
    meeting_id: string
    title: string
    scheduled_at: string
    total: number
    done: number
    completion_rate: number
  }[]
}

const TOKEN_KEY = 'meetflow.token'

export const tokenStore = {
  get: () => localStorage.getItem(TOKEN_KEY),
  set: (token: string) => localStorage.setItem(TOKEN_KEY, token),
  clear: () => localStorage.removeItem(TOKEN_KEY),
}

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message)
  }
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = tokenStore.get()
  const headers = new Headers(options.headers)
  if (token) headers.set('Authorization', `Bearer ${token}`)
  if (options.body && !(options.body instanceof FormData)) {
    headers.set('Content-Type', 'application/json')
  }

  const response = await fetch(`/api${path}`, { ...options, headers })
  // Only treat a 401 as an expired session when we actually sent a token.
  // A 401 on the login request itself means the credentials were wrong.
  if (response.status === 401 && token) {
    tokenStore.clear()
    window.location.hash = '#/login'
    throw new ApiError('Sesión expirada', 401)
  }
  if (!response.ok) {
    const detail = await response.json().catch(() => ({}))
    const message =
      typeof detail.detail === 'string' ? detail.detail : `Error ${response.status}`
    throw new ApiError(message, response.status)
  }
  if (response.status === 204) return undefined as T
  return (await response.json()) as T
}

export const api = {
  config: () => request<{ require_auth: boolean }>('/config'),
  login: (email: string, password: string) =>
    request<{ access_token: string }>('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    }),
  me: () => request<User>('/auth/me'),
  changePassword: (current_password: string, new_password: string) =>
    request<void>('/auth/change-password', {
      method: 'POST',
      body: JSON.stringify({ current_password, new_password }),
    }),

  listUsers: () => request<User[]>('/users'),
  createUser: (body: { full_name: string; email?: string; password?: string; role?: Role }) =>
    request<User>('/users', { method: 'POST', body: JSON.stringify(body) }),
  updateUser: (
    id: string,
    body: Partial<{ full_name: string; role: Role; is_active: boolean; password: string }>,
  ) => request<User>(`/users/${id}`, { method: 'PATCH', body: JSON.stringify(body) }),

  listMeetings: (search?: string) =>
    request<MeetingSummary[]>(`/meetings${search ? `?search=${encodeURIComponent(search)}` : ''}`),
  getMeeting: (id: string) => request<Meeting>(`/meetings/${id}`),
  downloadMeetingPdf: async (id: string, filename: string) => {
    const token = tokenStore.get()
    const headers = new Headers()
    if (token) headers.set('Authorization', `Bearer ${token}`)
    const response = await fetch(`/api/meetings/${id}/pdf`, { headers })
    if (!response.ok) throw new ApiError(`No se pudo generar el PDF (${response.status})`, response.status)
    const blob = await response.blob()
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = filename
    document.body.appendChild(link)
    link.click()
    link.remove()
    URL.revokeObjectURL(url)
  },
  createMeeting: (body: {
    title: string
    description?: string | null
    scheduled_at: string
    location?: string | null
    participant_ids: string[]
    agenda_items: { title: string; details?: string | null; duration_minutes: number }[]
  }) => request<Meeting>('/meetings', { method: 'POST', body: JSON.stringify(body) }),
  updateMeeting: (id: string, body: Record<string, unknown>) =>
    request<Meeting>(`/meetings/${id}`, { method: 'PATCH', body: JSON.stringify(body) }),
  deleteMeeting: (id: string) => request<void>(`/meetings/${id}`, { method: 'DELETE' }),
  addAgendaItem: (id: string, body: { title: string; details?: string | null; duration_minutes: number }) =>
    request<AgendaItem>(`/meetings/${id}/agenda`, { method: 'POST', body: JSON.stringify(body) }),
  updateAgendaItem: (id: string, itemId: string, body: Record<string, unknown>) =>
    request<AgendaItem>(`/meetings/${id}/agenda/${itemId}`, { method: 'PATCH', body: JSON.stringify(body) }),
  deleteAgendaItem: (id: string, itemId: string) =>
    request<void>(`/meetings/${id}/agenda/${itemId}`, { method: 'DELETE' }),
  uploadAudio: (id: string, file: Blob, filename: string) => {
    const form = new FormData()
    form.append('file', file, filename)
    return request<{ detail: string }>(`/meetings/${id}/audio`, { method: 'POST', body: form })
  },
  deleteAudio: (id: string) => request<void>(`/meetings/${id}/audio`, { method: 'DELETE' }),
  setTranscript: (id: string, transcript: string) =>
    request<Meeting>(`/meetings/${id}/transcript`, { method: 'POST', body: JSON.stringify({ transcript }) }),
  analyze: (id: string) => request<Meeting>(`/meetings/${id}/analyze`, { method: 'POST' }),
  reprocess: (id: string) => request<{ detail: string }>(`/meetings/${id}/reprocess`, { method: 'POST' }),

  listTasks: (params: { assignee_id?: string; meeting_id?: string; status?: TaskStatus } = {}) => {
    const query = new URLSearchParams(Object.entries(params).filter(([, v]) => v) as [string, string][])
    return request<Task[]>(`/tasks${query.toString() ? `?${query}` : ''}`)
  },
  myTasks: () => request<Task[]>('/tasks/mine'),
  createTask: (body: {
    title: string
    description?: string | null
    assignee_id?: string | null
    meeting_id?: string | null
  }) => request<Task>('/tasks', { method: 'POST', body: JSON.stringify(body) }),
  updateTask: (id: string, body: Record<string, unknown>) =>
    request<Task>(`/tasks/${id}`, { method: 'PATCH', body: JSON.stringify(body) }),
  deleteTask: (id: string) => request<void>(`/tasks/${id}`, { method: 'DELETE' }),

  notifications: () => request<Notification[]>('/notifications'),
  markRead: (id: string) => request<Notification>(`/notifications/${id}/read`, { method: 'POST' }),

  dashboard: () => request<Dashboard>('/dashboard'),
}
