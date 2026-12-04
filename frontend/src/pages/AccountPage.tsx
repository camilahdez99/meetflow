import { useState } from 'react'

import { api } from '../lib/api'
import { useAuth } from '../lib/auth'

export default function AccountPage() {
  const { user } = useAuth()
  const [current, setCurrent] = useState('')
  const [next, setNext] = useState('')
  const [confirm, setConfirm] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  const submit = async (event: React.FormEvent) => {
    event.preventDefault()
    setError(null)
    setNotice(null)
    if (next.length < 8) {
      setError('La nueva contraseña debe tener al menos 8 caracteres.')
      return
    }
    if (next !== confirm) {
      setError('La confirmación no coincide con la nueva contraseña.')
      return
    }
    setBusy(true)
    try {
      await api.changePassword(current, next)
      setCurrent('')
      setNext('')
      setConfirm('')
      setNotice('Tu contraseña se actualizó correctamente.')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'No fue posible cambiar la contraseña')
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <div className="page-header">
        <h2>Mi cuenta</h2>
      </div>

      <div className="grid two">
        <div className="card">
          <h3>Datos</h3>
          <p>
            <strong>{user?.full_name}</strong>
          </p>
          <p className="muted">{user?.email}</p>
          <p className="muted">{user?.role === 'admin' ? 'Administrador' : 'Miembro'}</p>
        </div>

        <form className="card" onSubmit={submit}>
          <h3>Cambiar mi contraseña</h3>
          {error && <div className="error">{error}</div>}
          {notice && <div className="notice">{notice}</div>}
          <div className="field">
            <label htmlFor="current">Contraseña actual</label>
            <input
              id="current"
              type="password"
              value={current}
              onChange={(e) => setCurrent(e.target.value)}
              required
            />
          </div>
          <div className="field">
            <label htmlFor="next">Nueva contraseña (mín. 8)</label>
            <input
              id="next"
              type="password"
              minLength={8}
              value={next}
              onChange={(e) => setNext(e.target.value)}
              required
            />
          </div>
          <div className="field">
            <label htmlFor="confirm">Confirmar nueva contraseña</label>
            <input
              id="confirm"
              type="password"
              minLength={8}
              value={confirm}
              onChange={(e) => setConfirm(e.target.value)}
              required
            />
          </div>
          <button type="submit" disabled={busy}>
            {busy ? 'Guardando…' : 'Actualizar contraseña'}
          </button>
        </form>
      </div>
    </>
  )
}
