import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '../lib/api'

export default function MatchesPanel({ tournamentId }: { tournamentId: number }) {
  const navigate = useNavigate()
  const queryClient = useQueryClient()

  const matchesQuery = useQuery({
    queryKey: ['matches', tournamentId],
    queryFn: () => api.listMatches(tournamentId),
  })

  const matches = matchesQuery.data ?? []
  const nextNumber = matches.reduce((m, x) => Math.max(m, x.match_number), 0) + 1

  const [matchNumber, setMatchNumber] = useState('')
  const [map, setMap] = useState('')

  const createMatch = useMutation({
    mutationFn: () =>
      api.createMatch(tournamentId, {
        match_number: Number(matchNumber || nextNumber),
        map: map.trim() || null,
      }),
    onSuccess: (m) => {
      queryClient.invalidateQueries({ queryKey: ['matches', tournamentId] })
      setMatchNumber('')
      setMap('')
      navigate(`/tournaments/${tournamentId}/matches/${m.id}`)
    },
  })

  return (
    <section className="card">
      <h2>Matches {matches.length > 0 && <span className="muted">· {matches.length}</span>}</h2>

      <div className="row">
        <label className="field" style={{ flex: '0 0 130px' }}>
          <span>Match #</span>
          <input
            placeholder={String(nextNumber)}
            value={matchNumber}
            onChange={(e) => setMatchNumber(e.target.value.replace(/\D/g, ''))}
          />
        </label>
        <label className="field" style={{ flex: 1 }}>
          <span>Map (optional)</span>
          <input value={map} onChange={(e) => setMap(e.target.value)} placeholder="Erangel" />
        </label>
        <button
          className="primary"
          style={{ alignSelf: 'flex-end' }}
          disabled={createMatch.isPending}
          onClick={() => createMatch.mutate()}
        >
          {createMatch.isPending ? 'Creating…' : 'Create match'}
        </button>
      </div>
      {createMatch.isError && <p className="error">{(createMatch.error as Error).message}</p>}

      {matchesQuery.isLoading && <p className="muted">Loading matches…</p>}
      {!matchesQuery.isLoading && matches.length === 0 && (
        <p className="muted">No matches yet. Create match #1 to start uploading screenshots.</p>
      )}

      <ul className="list" style={{ marginTop: 12 }}>
        {matches.map((m) => (
          <li key={m.id}>
            <button
              className="match-row"
              onClick={() => navigate(`/tournaments/${tournamentId}/matches/${m.id}`)}
            >
              <span>
                <strong>Match #{m.match_number}</strong>
                {m.map && <span className="muted"> · {m.map}</span>}
              </span>
              <span className={`pill ${m.status}`}>{m.status}</span>
            </button>
          </li>
        ))}
      </ul>
    </section>
  )
}
