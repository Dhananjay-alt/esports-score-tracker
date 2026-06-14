import { Link, Route, Routes } from 'react-router-dom'
import HomePage from './pages/HomePage'
import TournamentPage from './pages/TournamentPage'
import MatchPage from './pages/MatchPage'
import StandingsPage from './pages/StandingsPage'
import LoginPage from './pages/LoginPage'
import { useAuth } from './lib/auth'

export default function App() {
  const { session, loading, signOut } = useAuth()

  if (loading) {
    return <div className="content"><p className="muted">Loading…</p></div>
  }

  if (!session) {
    return (
      <div className="app">
        <header className="topbar">
          <span className="brand">🏆 Score Tracker</span>
          <span className="brand-sub">screenshot → points table → standings</span>
        </header>
        <main className="content">
          <LoginPage />
        </main>
      </div>
    )
  }

  return (
    <div className="app">
      <header className="topbar">
        <Link to="/" className="brand">
          🏆 Score Tracker
        </Link>
        <span className="brand-sub">screenshot → points table → standings</span>
        <span className="topbar-spacer" />
        <span className="muted" style={{ fontSize: 13 }}>{session.user.email}</span>
        <button className="link" onClick={() => signOut()}>
          Sign out
        </button>
      </header>

      <main className="content">
        <Routes>
          <Route path="/" element={<HomePage />} />
          <Route path="/tournaments/:id" element={<TournamentPage />} />
          <Route path="/tournaments/:id/standings" element={<StandingsPage />} />
          <Route path="/tournaments/:id/matches/:matchId" element={<MatchPage />} />
          <Route path="*" element={<p>Not found. <Link to="/">Go home</Link></p>} />
        </Routes>
      </main>
    </div>
  )
}
