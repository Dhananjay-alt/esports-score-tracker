import { Link, Route, Routes } from 'react-router-dom'
import HomePage from './pages/HomePage'
import TournamentPage from './pages/TournamentPage'
import MatchPage from './pages/MatchPage'
import StandingsPage from './pages/StandingsPage'

export default function App() {
  return (
    <div className="app">
      <header className="topbar">
        <Link to="/" className="brand">
          🏆 Score Tracker
        </Link>
        <span className="brand-sub">screenshot → points table → standings</span>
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
