import { Link, useParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { api, ApiError } from '../lib/api'

export default function StandingsPage() {
  const { id } = useParams()
  const tournamentId = Number(id)

  const standingsQuery = useQuery({
    queryKey: ['standings', tournamentId],
    queryFn: () => api.getStandings(tournamentId),
    enabled: Number.isFinite(tournamentId),
  })

  async function download(fmt: 'csv' | 'png') {
    const blob = await api.downloadStandings(tournamentId, fmt)
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `standings.${fmt}`
    a.click()
    URL.revokeObjectURL(url)
  }

  if (standingsQuery.isLoading) return <p className="muted">Loading standings…</p>
  if (standingsQuery.isError) {
    const err = standingsQuery.error
    const notFound = err instanceof ApiError && err.status === 404
    return (
      <div className="card">
        <p className="error">{notFound ? `Tournament #${id} not found.` : (err as Error).message}</p>
        <Link to="/" className="link">← Home</Link>
      </div>
    )
  }

  const standings = standingsQuery.data!

  return (
    <div className="stack">
      <section className="card">
        <Link to={`/tournaments/${tournamentId}`} className="link">← Back to tournament</Link>
        <div className="row" style={{ justifyContent: 'space-between', alignItems: 'flex-start' }}>
          <div>
            <h2 style={{ margin: '8px 0 4px' }}>Overall standings</h2>
            <p className="muted" style={{ margin: 0 }}>
              {standings.scoring_scheme} · {standings.matches_counted} confirmed{' '}
              {standings.matches_counted === 1 ? 'match' : 'matches'} counted · tiebreakers:{' '}
              {standings.tiebreakers.join(' → ')}
            </p>
          </div>
          {standings.rows.length > 0 && (
            <div className="row">
              <button className="ghost" onClick={() => download('csv')}>⤓ CSV</button>
              <button className="ghost" onClick={() => download('png')}>⤓ PNG</button>
            </div>
          )}
        </div>
      </section>

      <section className="card">
        {standings.rows.length === 0 ? (
          <p className="muted">
            No standings yet — confirm at least one match with assigned teams.
          </p>
        ) : (
          <div className="table-wrap">
            <table className="standings">
              <thead>
                <tr>
                  <th>#</th>
                  <th className="left">Team</th>
                  <th>Played</th>
                  <th>Total</th>
                  <th title="placement points (first tiebreaker)">Place pts</th>
                  <th>Finishes</th>
                  <th title="#1 placements">Wins</th>
                  <th title="best single-match placement">Best</th>
                </tr>
              </thead>
              <tbody>
                {standings.rows.map((r) => (
                  <tr key={r.team_id} className={r.rank === 1 ? 'leader' : ''}>
                    <td className="rank">{r.rank}</td>
                    <td className="left team">{r.team_name}</td>
                    <td>{r.matches_played}</td>
                    <td className="total">{r.total_points}</td>
                    <td>{r.placement_points}</td>
                    <td>{r.total_finishes}</td>
                    <td>{r.wins}</td>
                    <td>#{r.best_placement}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  )
}
