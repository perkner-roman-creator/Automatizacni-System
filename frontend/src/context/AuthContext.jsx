import { createContext, useState, useContext, useEffect } from 'react'
import axios from 'axios'

export const AuthContext = createContext(null)

export const AuthProvider = ({ children }) => {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(true)
  const [token, setToken] = useState(() => localStorage.getItem('token'))

  useEffect(() => {
    const initializeAuth = async () => {
      const storedToken = localStorage.getItem('token')
      console.log('AuthContext initializing, token:', storedToken ? storedToken.substring(0, 20) + '...' : 'none')
      
      if (storedToken) {
        axios.defaults.headers.common['Authorization'] = `Bearer ${storedToken}`
        console.log('Headers set:', axios.defaults.headers.common)
        console.log('Calling /api/auth/me...')
        try {
          console.log('Before axios.get')
          const response = await axios.get('/api/auth/me', {
            timeout: 5000
          })
          console.log('After axios.get, response:', response.data)
          setUser(response.data)
          setToken(storedToken)
        } catch (error) {
          console.error('Axios error caught:')
          console.error('Status:', error.response?.status)
          console.error('Data:', error.response?.data)
          console.error('Message:', error.message)
          localStorage.removeItem('token')
          setToken(null)
          delete axios.defaults.headers.common['Authorization']
        }
      }
      
      console.log('Setting loading to false')
      setLoading(false)
    }
    
    initializeAuth()
  }, [])

  const login = async (username, password) => {
    console.log('Login called with:', username)
    
    try {
      // Nejdřív zkusme vidět, zda je backend dostupný
      console.log('Testing backend connectivity...')
      try {
        const testRes = await fetch('/health', {
          method: 'GET'
        })
        console.log('Backend health check status:', testRes.status)
      } catch (e) {
        console.error('Backend not accessible:', e.message)
      }
      
      const params = new URLSearchParams()
      params.append('username', username)
      params.append('password', password)
      
      console.log('Calling fetch to /api/auth/login')
      
      const res = await fetch('/api/auth/login', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/x-www-form-urlencoded'
        },
        body: params.toString()
      })
      
      console.log('Fetch response received, status:', res.status)
      const data = await res.json()
      console.log('Response JSON parsed:', data)
      
      if (!res.ok) {
        throw new Error(data.detail || 'Login failed')
      }
      
      const { access_token } = data
      localStorage.setItem('token', access_token)
      setToken(access_token)
      axios.defaults.headers.common['Authorization'] = `Bearer ${access_token}`
      
      try {
        const meRes = await fetch('/api/auth/me', {
          headers: {
            'Authorization': `Bearer ${access_token}`
          }
        })
        const userData = await meRes.json()
        console.log('User data:', userData)
        setUser(userData)
      } catch (error) {
        console.error('Failed to fetch user after login', error)
      }
    } catch (error) {
      console.error('Login error:', error.message, error)
      throw error
    }
  }

  const logout = async () => {
    try {
      const storedToken = localStorage.getItem('token')
      if (storedToken) {
        await fetch('/api/auth/logout', {
          method: 'POST',
          headers: {
            'Authorization': `Bearer ${storedToken}`
          }
        })
      }
    } catch (error) {
      console.error('Logout error:', error)
    }
    localStorage.removeItem('token')
    setToken(null)
    setUser(null)
    delete axios.defaults.headers.common['Authorization']
  }

  return (
    <AuthContext.Provider value={{ user, loading, login, logout, isAdmin: user?.is_admin || false }}>
      {children}
    </AuthContext.Provider>
  )
}
