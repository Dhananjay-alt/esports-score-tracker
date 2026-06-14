import { useEffect } from 'react'
import { Link, useParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { api, ApiError } from '../lib/api'
import { rememberTournament } from '../lib/recent'
import RosterEditor from '../components/RosterEditor'
import MatchesPanel from '../components/MatchesPanel'

export default function TournamentPage() {
  const { id } = useParams()
  const tournamentId = Number(id)

  const tournamentQuery = useQuery({
    queryKey: ['tournament', tournamentId],
    queryFn: () => api.getTournament(tournamentId),
    enabled: Number.isFinite(tournamentId),
  })

  const tournament = tournamentQuery.data
  useEffect(() => {
    if (tournament) rememberTournament({ id: tournament.id, name: tournament.name })
  }, [tournament])

  if (tournamentQuery.isLoading) return <p className="muted">Loading tournament…</p>

  if (tournamentQuery.isError) {
    const err = tournamentQuery.error
    const notFound = err instanceof ApiError && err.status === 404
    return (
      <div className="card">
        <p className="error">
          {notFound ? `Tournament #${id} not found.` : (err as Error).message}
        </p>
        <Link to="/" className="link">
          ← Back home
        </Link>
      </div>
    )
  }

  if (!tournament) return null

  return (
    <div className="stack">
      <section className="card">
        <div className="row" style={{ justifyContent: 'space-between' }}>
          <div>
            <h2 style={{ marginBottom: 4 }}>{tournament.name}</h2>
            <p className="muted" style={{ margin: 0 }}>
              {tournament.game} · scoring: <strong>{tournament.scoring_scheme.name}</strong> ·{' '}
              {tournament.scoring_scheme.points_per_finish} pt / finish
            </p>
          </div>
          <Link to={`/tournaments/${tournament.id}/standings`} className="ghost" style={{ textDecoration: 'none' }}>
            🏆 Standings
          </Link>
        </div>
      </section>

      <MatchesPanel tournamentId={tournament.id} />
      <RosterEditor tournamentId={tournament.id} />
    </div>
  )
}
