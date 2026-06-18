import { createContext, useContext, useState, useEffect } from 'react'
import { login as apiLogin } from './api'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => {
    try { return JSON.parse(localStorage.getItem('rag_user')) } catch { return null }
  })
  const [token, setToken] = useState(() => localStorage.getItem('rag_token') || null)

  const login = async (username, password) => {
    const { data } = await apiLogin(username, password)
    localStorage.setItem('rag_token', data.access_token)
    localStorage.setItem('rag_user', JSON.stringify(data.user))
    setToken(data.access_token)
    setUser(data.user)
    return data.user
  }

  const logout = () => {
    localStorage.removeItem('rag_token')
    localStorage.removeItem('rag_user')
    setToken(null)
    setUser(null)
  }

  const isAdmin = user?.role === 'admin'
  const isEditor = user?.role === 'editor' || isAdmin
  const canIngest = isEditor

  return (
    <AuthContext.Provider value={{ user, token, login, logout, isAdmin, isEditor, canIngest }}>
      {children}
    </AuthContext.Provider>
  )
}

export const useAuth = () => useContext(AuthContext)
