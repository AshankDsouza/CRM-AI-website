import { useAuth } from '../auth/useAuth.js'

export default function Dashboard() {
  const { user, logout } = useAuth()

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand">CRM</div>
        <div className="topbar-right">
          <span className="muted">{user.email}</span>
          <button className="secondary" onClick={logout}>
            Sign out
          </button>
        </div>
      </header>
      <main className="content">
        <h1>Hello, {user.full_name.split(' ')[0]} 👋</h1>
        <p className="muted">You're signed in. CRM features will appear here.</p>
      </main>
    </div>
  )
}
