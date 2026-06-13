import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '../lib/api'

const SQUAD_SIZE = 4

function emptyPlayers() {
  return Array.from({ length: SQUAD_SIZE }, () => '')
}

export default function RosterEditor({ tournamentId }: { tournamentId: number }) {
  const queryClient = useQueryClient()
  const rosterQuery = useQuery({
    queryKey: ['roster', tournamentId],
    queryFn: () => api.getRoster(tournamentId),
  })

  const [name, setName] = useState('')
  const [tag, setTag] = useState('')
  const [igns, setIgns] = useState<string[]>(emptyPlayers())

  const addTeam = useMutation({
    mutationFn: () =>
      api.addTeam(tournamentId, {
        name: name.trim(),
        tag: tag.trim() || null,
        players: igns.map((s) => s.trim()).filter(Boolean).map((ign) => ({ ign })),
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['roster', tournamentId] })
      setName('')
      setTag('')
      setIgns(emptyPlayers())
    },
  })

  const filledIgns = igns.filter((s) => s.trim()).length
  const teams = rosterQuery.data?.teams ?? []

  return (
    <div className="stack">
      <section className="card">
        <h2>Add team</h2>
        <div className="row">
          <label className="field" style={{ flex: 2 }}>
            <span>Team name</span>
            <input value={name} onChange={(e) => setName(e.target.value)} placeholder="Team Godlike" />
          </label>
          <label className="field" style={{ flex: 1 }}>
            <span>Tag (optional)</span>
            <input value={tag} onChange={(e) => setTag(e.target.value)} placeholder="GOD" />
          </label>
        </div>

        <div className="field">
          <span>Player IGNs ({SQUAD_SIZE} per squad)</span>
          {igns.map((v, i) => (
            <input
              key={i}
              value={v}
              onChange={(e) => setIgns((arr) => arr.map((x, idx) => (idx === i ? e.target.value : x)))}
              placeholder={`Player ${i + 1} IGN`}
              style={{ marginBottom: 6 }}
            />
          ))}
          <p className="hint">
            Paste IGNs exactly as in-game — CJK, Devanagari, accents and symbols are preserved.
          </p>
        </div>

        <div className="row">
          <button
            className="primary"
            disabled={!name.trim() || filledIgns === 0 || addTeam.isPending}
            onClick={() => addTeam.mutate()}
          >
            {addTeam.isPending ? 'Adding…' : 'Add team'}
          </button>
          {filledIgns > 0 && filledIgns !== SQUAD_SIZE && (
            <span className="hint">
              {filledIgns}/{SQUAD_SIZE} IGNs — you can save a partial squad.
            </span>
          )}
        </div>
        {addTeam.isError && <p className="error">{(addTeam.error as Error).message}</p>}
      </section>

      <section className="card">
        <h2>Roster {teams.length > 0 && <span className="muted">· {teams.length} teams</span>}</h2>

        {rosterQuery.isLoading && <p className="muted">Loading roster…</p>}
        {rosterQuery.isError && <p className="error">{(rosterQuery.error as Error).message}</p>}
        {!rosterQuery.isLoading && teams.length === 0 && (
          <p className="muted">No teams yet. Add your first team above.</p>
        )}

        <div className="team-grid">
          {teams.map((t) => (
            <div key={t.id} className="team-card">
              <div className="team-head">
                <strong>{t.name}</strong>
                {t.tag && <span className="badge">{t.tag}</span>}
              </div>
              <ul className="player-list">
                {t.players.map((p) => (
                  <li key={p.id}>
                    <span className="ign">{p.ign}</span>
                    <span className="norm" title="normalized matching key">
                      {p.ign_normalized}
                    </span>
                  </li>
                ))}
                {t.players.length === 0 && <li className="muted">no players</li>}
              </ul>
            </div>
          ))}
        </div>
      </section>
    </div>
  )
}
