import { useState } from 'react'
import { useAuth } from '../hooks/useAuth'
import { LogIn, AlertCircle } from 'lucide-react'
import './LoginPage.css'

export default function LoginPage() {
  const { login } = useAuth()
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError('')
    setLoading(true)
    
    try {
      console.log('handleSubmit: calling login')
      await login(username, password)
      console.log('handleSubmit: login successful')
    } catch (err) {
      console.error('handleSubmit: error caught:', err)
      setError(err.response?.data?.detail || err.message || 'Chyba přihlášení')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="login-container">
      <div className="login-card">
        <div className="login-header">
          <LogIn size={48} />
          <h1>Výrobní řídicí systém</h1>
          <p>Přihlaste se do systému</p>
        </div>

        {error && (
          <div className="error-message">
            <AlertCircle size={20} />
            <span>{error}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="login-form">
          <div className="form-group">
            <label>Uživatelské jméno</label>
            <input
              type="text"
              value={username}
              onChange={e => setUsername(e.target.value)}
              placeholder="admin"
              required
              autoFocus
            />
          </div>

          <div className="form-group">
            <label>Heslo</label>
            <input
              type="password"
              value={password}
              onChange={e => setPassword(e.target.value)}
              placeholder="••••••••"
              required
            />
          </div>

          <button type="submit" disabled={loading} className="login-btn">
            {loading ? 'Přihlašování...' : 'Přihlásit se'}
          </button>
        </form>

        <div className="login-footer">
          <small>
            admin / admin123
            <br />
            operator / operator123
          </small>
        </div>
      </div>
    </div>
  )
}
