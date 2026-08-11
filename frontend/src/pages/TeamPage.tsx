import { useCallback, useEffect, useState } from 'react'

import { api, type Role, type User } from '../lib/api'

export default function TeamPage() {
  const [users, setUsers] = useState<User[]>([])
  const [fullName, setFullName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [role, setRole] = useState<Role>('member')
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [pwEditId, setPwEditId] = useState<string | null>(null)
  const [pwValue, setPwValue] = useState('')

  const reload = useCallback(async () => {
    try {
      setUsers(await api.listUsers())
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Error cargando el equipo')
    }
  }, [])

  useEffect(() => {
    reload()
  }, [reload])

  const startPwEdit = (userId: string) => {
    setPwEditId(userId)
    setPwValue('')
    setError(null)
    setNotice(null)
  }

  const savePassword = async (user: User) => {
    if (pwValue.trim().length < 8) {
      setError('La nueva contraseña debe tener al menos 8 caracteres.')
      return
    }
    setBusy(true)
    setError(null)
    try {
      await api.updateUser(user.id, { password: pwValue })
      setPwEditId(null)
      setPwValue('')
      setNotice(`Contraseña actualizada para ${user.full_name}.`)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'No fue posible cambiar la contraseña')
    } finally {
      setBusy(false)
    }
  }

  const createUser = async (event: React.FormEvent) => {
    event.preventDefault()
    setBusy(true)
    setError(null)
    try {
      await api.createUser({ email, full_name: fullName, password, role })
      setFullName('')
      setEmail('')
      setPassword('')
      setRole('member')
      await reload()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'No fue posible crear el usuario')
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <div className="page-header">
        <h2>Equipo</h2>
      </div>
      {error && <div className="error">{error}</div>}
      {notice && <div className="notice">{notice}</div>}

      <div className="grid two">
        <div className="card">
          <h3>Integrantes</h3>
          <table>
            <thead>
              <tr>
                <th>Nombre</th>
                <th>Correo</th>
                <th>Rol</th>
                <th>Estado</th>
                <th>Contraseña</th>
              </tr>
            </thead>
            <tbody>
              {users.map((user) => (
                <tr key={user.id}>
                  <td>{user.full_name}</td>
                  <td>{user.email}</td>
                  <td>
                    <select
                      value={user.role}
                      onChange={(event) =>
                        api.updateUser(user.id, { role: event.target.value as Role }).then(reload)
                      }
                    >
                      <option value="member">Miembro</option>
                      <option value="admin">Administrador</option>
                    </select>
                  </td>
                  <td>
                    <button
                      className="link"
                      onClick={() => api.updateUser(user.id, { is_active: !user.is_active }).then(reload)}
                    >
                      {user.is_active ? 'Desactivar' : 'Activar'}
                    </button>
                  </td>
                  <td>
                    {pwEditId === user.id ? (
                      <div className="row" style={{ gap: 6 }}>
                        <input
                          type="password"
                          autoFocus
                          placeholder="Nueva (mín. 8)"
                          minLength={8}
                          style={{ width: 150 }}
                          value={pwValue}
                          onChange={(event) => setPwValue(event.target.value)}
                          onKeyDown={(event) => {
                            if (event.key === 'Enter') savePassword(user)
                            if (event.key === 'Escape') setPwEditId(null)
                          }}
                        />
                        <button disabled={busy} onClick={() => savePassword(user)}>
                          Guardar
                        </button>
                        <button className="link" disabled={busy} onClick={() => setPwEditId(null)}>
                          Cancelar
                        </button>
                      </div>
                    ) : (
                      <button className="link" onClick={() => startPwEdit(user.id)}>
                        Cambiar
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <form className="card" onSubmit={createUser}>
          <h3>Nuevo integrante</h3>
          <div className="field">
            <label htmlFor="name">Nombre completo</label>
            <input id="name" value={fullName} onChange={(e) => setFullName(e.target.value)} required />
          </div>
          <div className="field">
            <label htmlFor="mail">Correo</label>
            <input id="mail" type="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
          </div>
          <div className="field">
            <label htmlFor="pass">Contraseña inicial (mín. 8)</label>
            <input
              id="pass"
              type="password"
              minLength={8}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
            />
          </div>
          <div className="field">
            <label htmlFor="role">Rol</label>
            <select id="role" value={role} onChange={(e) => setRole(e.target.value as Role)}>
              <option value="member">Miembro</option>
              <option value="admin">Administrador</option>
            </select>
          </div>
          <button type="submit" disabled={busy}>
            Crear integrante
          </button>
        </form>
      </div>
    </>
  )
}
