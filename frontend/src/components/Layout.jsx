import { Outlet, NavLink, useNavigate } from 'react-router-dom'
import { useAuth } from '../AuthContext'
import { MessageSquare, FileText, BarChart2, LogOut, Brain, Shield } from 'lucide-react'

export default function Layout() {
  const { user, logout, isAdmin, canIngest } = useAuth()
  const navigate = useNavigate()

  const handleLogout = () => { logout(); navigate('/login') }

  const navCls = ({ isActive }) =>
    `flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm transition-colors ${
      isActive
        ? 'bg-blue-600 text-white'
        : 'text-slate-400 hover:text-slate-200 hover:bg-slate-800'
    }`

  const roleBadge = {
    admin: 'bg-red-900 text-red-300',
    editor: 'bg-blue-900 text-blue-300',
    viewer: 'bg-slate-700 text-slate-300',
  }

  return (
    <div className="flex h-screen bg-slate-950">
      {/* Sidebar */}
      <aside className="w-60 flex flex-col bg-slate-900 border-r border-slate-800 p-4 shrink-0">
        {/* Logo */}
        <div className="flex items-center gap-2 mb-8 px-1">
          <div className="w-8 h-8 bg-blue-600 rounded-lg flex items-center justify-center">
            <Brain size={16} className="text-white" />
          </div>
          <span className="font-semibold text-slate-100 text-sm leading-tight">
            Enterprise RAG<br />
            <span className="text-xs font-normal text-slate-400">Knowledge Assistant</span>
          </span>
        </div>

        {/* Nav */}
        <nav className="flex flex-col gap-1 flex-1">
          <NavLink to="/" end className={navCls}>
            <MessageSquare size={16} /> Chat
          </NavLink>
          {canIngest && (
            <NavLink to="/documents" className={navCls}>
              <FileText size={16} /> Documents
            </NavLink>
          )}
          {isAdmin && (
            <NavLink to="/admin" className={navCls}>
              <BarChart2 size={16} /> Admin Dashboard
            </NavLink>
          )}
        </nav>

        {/* User info */}
        <div className="border-t border-slate-800 pt-4 mt-4">
          <div className="flex items-center gap-2 mb-3 px-1">
            <div className="w-7 h-7 rounded-full bg-slate-700 flex items-center justify-center text-xs font-semibold text-slate-300 shrink-0">
              {user?.username?.[0]?.toUpperCase()}
            </div>
            <div className="min-w-0">
              <p className="text-sm text-slate-200 font-medium truncate">{user?.username}</p>
              <span className={`text-xs px-1.5 py-0.5 rounded font-medium ${roleBadge[user?.role] || roleBadge.viewer}`}>
                {user?.role}
              </span>
            </div>
          </div>
          <button
            onClick={handleLogout}
            className="flex items-center gap-2 w-full px-3 py-2 text-sm text-slate-400 hover:text-slate-200 hover:bg-slate-800 rounded-lg transition-colors"
          >
            <LogOut size={14} /> Sign out
          </button>
        </div>
      </aside>

      {/* Main content */}
      <main className="flex-1 overflow-hidden">
        <Outlet />
      </main>
    </div>
  )
}
