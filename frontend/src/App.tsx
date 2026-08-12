import { NavLink, Navigate, Route, Routes } from 'react-router-dom'

import { useAuth } from './lib/auth'
import AccountPage from './pages/AccountPage'
import DashboardPage from './pages/DashboardPage'
import LoginPage from './pages/LoginPage'
import MeetingDetailPage from './pages/MeetingDetailPage'
import MeetingsPage from './pages/MeetingsPage'
import MyTasksPage from './pages/MyTasksPage'
import NewMeetingPage from './pages/NewMeetingPage'
import TeamPage from './pages/TeamPage'

// Uso interno de equipo en un PC compartido: las vistas personales quedan
// ocultas del menú (el código y las rutas se conservan). Poner en true para
// volver a mostrarlas si el sistema pasa a ser por usuario.
const SHOW_PERSONAL_NAV = false

function Shell({ children }: { children: React.ReactNode }) {
  const { user, logout, requireAuth } = useAuth()
  return (
    <div className="layout">
      <aside className="sidebar">
        <h1>MeetFlow</h1>
        <div className="tagline">TodayMind Corp · 100% en red interna</div>
        <nav>
          <NavLink to="/" end className={({ isActive }) => (isActive ? 'active' : '')}>
            Dashboard
          </NavLink>
          <NavLink to="/reuniones" className={({ isActive }) => (isActive ? 'active' : '')}>
            Reuniones
          </NavLink>
          {SHOW_PERSONAL_NAV && (
            <>
              <NavLink to="/mis-tareas" className={({ isActive }) => (isActive ? 'active' : '')}>
                Mis tareas
              </NavLink>
              <NavLink to="/mi-cuenta" className={({ isActive }) => (isActive ? 'active' : '')}>
                Mi cuenta
              </NavLink>
            </>
          )}
          {user?.role === 'admin' && (
            <NavLink to="/equipo" className={({ isActive }) => (isActive ? 'active' : '')}>
              Equipo
            </NavLink>
          )}
        </nav>
        <div className="spacer" />
        <div className="user">
          {requireAuth ? (
            <>
              <div>{user?.full_name}</div>
              <div>{user?.role === 'admin' ? 'Administrador' : 'Miembro'}</div>
              <button className="link" onClick={logout} style={{ marginTop: 8, color: '#93c5fd' }}>
                Cerrar sesión
              </button>
            </>
          ) : (
            <>
              <div style={{ color: 'white', fontWeight: 600 }}>TodayMind Corp</div>
              <div>Uso interno del equipo</div>
            </>
          )}
        </div>
      </aside>
      <main className="content">{children}</main>
    </div>
  )
}

export default function App() {
  const { user, loading } = useAuth()

  if (loading) {
    return <div style={{ padding: 40 }}>Cargando…</div>
  }

  if (!user) {
    return (
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="*" element={<Navigate to="/login" replace />} />
      </Routes>
    )
  }

  return (
    <Shell>
      <Routes>
        <Route path="/" element={<DashboardPage />} />
        <Route path="/reuniones" element={<MeetingsPage />} />
        <Route path="/reuniones/nueva" element={<NewMeetingPage />} />
        <Route path="/reuniones/:id" element={<MeetingDetailPage />} />
        <Route path="/mis-tareas" element={<MyTasksPage />} />
        <Route path="/mi-cuenta" element={<AccountPage />} />
        {user.role === 'admin' && <Route path="/equipo" element={<TeamPage />} />}
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </Shell>
  )
}
