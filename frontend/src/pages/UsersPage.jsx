import { useState, useEffect, useMemo } from 'react'
import { Plus, Edit, Trash2, AlertCircle, Search, Filter } from 'lucide-react'
import './UsersPage.css'
import { useToast } from '../components/ToastProvider'
import { useAuth } from '../hooks/useAuth'

const API_BASE = 'http://127.0.0.1:8000'

export default function UsersPage() {
  const { isAdmin } = useAuth()
  const [users, setUsers] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [showForm, setShowForm] = useState(false)
  const [editingId, setEditingId] = useState(null)
  const { push: notify } = useToast()
  const [formData, setFormData] = useState({
    username: '',
    email: '',
    password: '',
    full_name: '',
    is_admin: false
  })
  const [formErrors, setFormErrors] = useState({})
  const [search, setSearch] = useState('')
  const [roleFilter, setRoleFilter] = useState('all')
  const [statusFilter, setStatusFilter] = useState('all')
  const [sort, setSort] = useState({ key: 'username', dir: 'asc' })
  const [auditLogs, setAuditLogs] = useState([])

  useEffect(() => {
    fetchUsers()
    if (isAdmin) {
      fetchAudit()
    }
  }, [isAdmin])

  const fetchUsers = async () => {
    try {
      const token = localStorage.getItem('token')
      const res = await fetch(`${API_BASE}/api/users`, {
        headers: { 'Authorization': `Bearer ${token}` }
      })
      if (res.ok) {
        setUsers(await res.json())
        setError('')
      } else {
        setError('Chyba při načítání uživatelů')
        notify('error', 'Chyba při načítání uživatelů')
      }
    } catch (err) {
      setError(err.message)
      notify('error', err.message)
    } finally {
      setLoading(false)
    }
  }

  const fetchAudit = async () => {
    try {
      const token = localStorage.getItem('token')
      const res = await fetch(`${API_BASE}/api/audit/logs`, {
        headers: { 'Authorization': `Bearer ${token}` }
      })
      if (res.ok) {
        setAuditLogs(await res.json())
      }
    } catch (err) {
      console.error('Audit log fetch failed', err)
    }
  }

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError('')

    const errs = {}
    if (!formData.username) errs.username = 'Uživatelské jméno je povinné'
    const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/
    if (!emailRegex.test(formData.email)) errs.email = 'Neplatný email'
    if (!editingId) {
      if (!formData.password || formData.password.length < 6) errs.password = 'Heslo musí mít alespoň 6 znaků'
    } else if (formData.password && formData.password.length < 6) {
      errs.password = 'Heslo musí mít alespoň 6 znaků'
    }
    setFormErrors(errs)
    if (Object.keys(errs).length > 0) {
      notify('error', 'Opravte chyby ve formuláři')
      return
    }

    try {
      const token = localStorage.getItem('token')
      
      if (editingId) {
        // Update
        const res = await fetch(`${API_BASE}/api/users/${editingId}`, {
          method: 'PATCH',
          headers: {
            'Authorization': `Bearer ${token}`,
            'Content-Type': 'application/json'
          },
          body: JSON.stringify(formData)
        })
        if (res.ok) {
          fetchUsers()
          fetchAudit()
          setEditingId(null)
          setFormData({
            username: '',
            email: '',
            password: '',
            full_name: '',
            is_admin: false
          })
          setShowForm(false)
          notify('success', 'Uživatel byl upraven')
        } else {
          const data = await res.json().catch(() => null)
          const msg = data?.detail || 'Chyba při aktualizaci uživatele'
          setError(msg)
          notify('error', msg)
        }
      } else {
        // Create
        const res = await fetch(`${API_BASE}/api/users`, {
          method: 'POST',
          headers: {
            'Authorization': `Bearer ${token}`,
            'Content-Type': 'application/json'
          },
          body: JSON.stringify(formData)
        })
        if (res.ok) {
          fetchUsers()
          fetchAudit()
          setFormData({
            username: '',
            email: '',
            password: '',
            full_name: '',
            is_admin: false
          })
          setShowForm(false)
          notify('success', 'Uživatel byl vytvořen')
        } else {
          const data = await res.json()
          const msg = data.detail || 'Chyba při vytvoření uživatele'
          setError(msg)
          notify('error', msg)
        }
      }
    } catch (err) {
      setError(err.message)
      notify('error', err.message)
    }
  }

  const handleEdit = (user) => {
    setEditingId(user.id)
    setFormData({
      username: user.username,
      email: user.email,
      password: '',
      full_name: user.full_name,
      is_admin: user.is_admin
    })
    setShowForm(true)
  }

  const handleDelete = async (userId) => {
    if (!window.confirm('Opravdu chceš smazat tohoto uživatele?')) return

    try {
      const token = localStorage.getItem('token')
      const res = await fetch(`${API_BASE}/api/users/${userId}`, {
        method: 'DELETE',
        headers: { 'Authorization': `Bearer ${token}` }
      })
      if (res.ok) {
        fetchUsers()
        fetchAudit()
        notify('success', 'Uživatel byl smazán')
      } else {
        const data = await res.json().catch(() => null)
        const msg = data?.detail || 'Chyba při mazání uživatele'
        setError(msg)
        notify('error', msg)
      }
    } catch (err) {
      setError(err.message)
      notify('error', err.message)
    }
  }

  const filteredUsers = useMemo(() => {
    const term = search.toLowerCase()
    let list = users.filter(u => {
      const matchesText = `${u.username} ${u.email} ${u.full_name || ''}`.toLowerCase().includes(term)
      const matchesRole = roleFilter === 'all' ? true : roleFilter === 'admin' ? u.is_admin : !u.is_admin
      const matchesStatus = statusFilter === 'all' ? true : statusFilter === 'active' ? u.is_active : !u.is_active
      return matchesText && matchesRole && matchesStatus
    })

    list = list.sort((a, b) => {
      const dir = sort.dir === 'asc' ? 1 : -1
      if (sort.key === 'username') return a.username.localeCompare(b.username) * dir
      if (sort.key === 'email') return a.email.localeCompare(b.email) * dir
      if (sort.key === 'role') return (a.is_admin === b.is_admin ? 0 : a.is_admin ? 1 : -1) * dir
      if (sort.key === 'status') return (a.is_active === b.is_active ? 0 : a.is_active ? 1 : -1) * dir
      return 0
    })
    return list
  }, [users, search, roleFilter, statusFilter, sort])

  const toggleSort = (key) => {
    setSort(prev => prev.key === key ? { key, dir: prev.dir === 'asc' ? 'desc' : 'asc' } : { key, dir: 'asc' })
  }

  if (loading) return <div className="loading">Načítání...</div>

  return (
    <div className="users-page">
      <div className="users-header">
        <h1>Správa uživatelů</h1>
        {isAdmin && (
          <button 
            className="btn-primary"
            onClick={() => {
              setShowForm(!showForm)
              setEditingId(null)
              setFormData({ username: '', email: '', password: '', full_name: '', is_admin: false })
              setFormErrors({})
            }}
          >
            <Plus size={20} /> Nový uživatel
          </button>
        )}
      </div>

      <div className="users-filters">
          <div className="search-box">
            <Search size={16} />
            <input
              type="text"
              placeholder="Hledat uživatele (jméno, email)"
              value={search}
              onChange={e => setSearch(e.target.value)}
            />
          </div>
          <div className="filter-row">
            <label><Filter size={14} /> Role</label>
            <select value={roleFilter} onChange={e => setRoleFilter(e.target.value)}>
              <option value="all">Vše</option>
              <option value="admin">Admin</option>
              <option value="viewer">Viewer</option>
            </select>
          </div>
          <div className="filter-row">
            <label>Status</label>
            <select value={statusFilter} onChange={e => setStatusFilter(e.target.value)}>
              <option value="all">Vše</option>
              <option value="active">Aktivní</option>
              <option value="inactive">Neaktivní</option>
            </select>
          </div>
        </div>

      {error && (
        <div className="error-box">
          <AlertCircle size={20} />
          <span>{error}</span>
        </div>
      )}

      {isAdmin && showForm && (
        <form className="user-form" onSubmit={handleSubmit}>
          <h3>{editingId ? 'Editace uživatele' : 'Nový uživatel'}</h3>
          
          <div className="form-group">
            <label>Uživatelské jméno *</label>
            <input
              type="text"
              value={formData.username}
              onChange={e => setFormData({...formData, username: e.target.value})}
              required
              disabled={!!editingId}
              className={formErrors.username ? 'invalid' : ''}
            />
            {formErrors.username && <div className="field-error">{formErrors.username}</div>}
          </div>

          <div className="form-row">
            <div className="form-group">
              <label>Email *</label>
              <input
                type="email"
                value={formData.email}
                onChange={e => setFormData({...formData, email: e.target.value})}
                required
                className={formErrors.email ? 'invalid' : ''}
              />
              {formErrors.email && <div className="field-error">{formErrors.email}</div>}
            </div>

            <div className="form-group">
              <label>Jméno a příjmení</label>
              <input
                type="text"
                value={formData.full_name}
                onChange={e => setFormData({...formData, full_name: e.target.value})}
              />
            </div>
          </div>

          <div className="form-group">
            <label>Heslo {editingId ? '(ponechat prázdné pro zachování)' : '*'}</label>
            <input
              type="password"
              value={formData.password}
              onChange={e => setFormData({...formData, password: e.target.value})}
              required={!editingId}
              className={formErrors.password ? 'invalid' : ''}
            />
            {formErrors.password && <div className="field-error">{formErrors.password}</div>}
          </div>

          <div className="form-group checkbox">
            <input
              type="checkbox"
              id="is_admin"
              checked={formData.is_admin}
              onChange={e => setFormData({...formData, is_admin: e.target.checked})}
            />
            <label htmlFor="is_admin">Je administrátor</label>
          </div>

          <div className="form-actions">
            <button type="submit" className="btn-primary">
              {editingId ? 'Uložit změny' : 'Vytvořit uživatele'}
            </button>
            <button
              type="button"
              className="btn-secondary"
              onClick={() => {
                setShowForm(false)
                setEditingId(null)
              }}
            >
              Zrušit
            </button>
          </div>
        </form>
      )}

      <div className="users-list">
        <table>
          <thead>
            <tr>
              <th><button className="table-sort" type="button" onClick={() => toggleSort('username')}>Uživatelské jméno</button></th>
              <th><button className="table-sort" type="button" onClick={() => toggleSort('email')}>Email</button></th>
              <th>Jméno</th>
              <th><button className="table-sort" type="button" onClick={() => toggleSort('role')}>Role</button></th>
              <th><button className="table-sort" type="button" onClick={() => toggleSort('status')}>Status</button></th>
              {isAdmin && <th>Akce</th>}
            </tr>
          </thead>
          <tbody>
            {filteredUsers.map(user => (
              <tr key={user.id}>
                <td><strong>{user.username}</strong></td>
                <td>{user.email}</td>
                <td>{user.full_name}</td>
                <td>
                  <span className={`badge ${user.is_admin ? 'admin' : 'viewer'}`}>
                    {user.is_admin ? 'Admin' : 'Viewer'}
                  </span>
                </td>
                <td>
                  <span className={`status ${user.is_active ? 'active' : 'inactive'}`}>
                    {user.is_active ? 'Aktivní' : 'Neaktivní'}
                  </span>
                </td>
                {isAdmin && (
                  <td className="actions">
                    <button
                      className="btn-edit"
                      onClick={() => handleEdit(user)}
                      title="Editovat"
                    >
                      <Edit size={18} />
                    </button>
                    <button
                      className="btn-delete"
                      onClick={() => handleDelete(user.id)}
                      title="Smazat"
                    >
                      <Trash2 size={18} />
                    </button>
                  </td>
                )}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {isAdmin && (
        <div className="audit-log">
          <h3>Audit log</h3>
          {auditLogs.length === 0 ? (
            <div className="audit-empty">Žádné záznamy</div>
          ) : (
            <ul>
              {auditLogs.map(log => (
                <li key={log.id}>
                  <span className="audit-time">{new Date(log.created_at).toLocaleString('cs-CZ')}</span>
                  <span className="audit-text">{log.detail || log.action}</span>
                  <span className="audit-actor">{log.actor_username || 'unknown'}</span>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  )
}
