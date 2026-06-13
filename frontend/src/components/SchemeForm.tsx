import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { api } from '../lib/api'
import type { ScoringScheme } from '../lib/types'

interface PlacementRow {
  rank: string
  points: string
}

// Sensible BGMI starting point the user can tweak.
const DEFAULT_ROWS: PlacementRow[] = [
  { rank: '1', points: '10' },
  { rank: '2', points: '6' },
  { rank: '3', points: '5' },
  { rank: '4', points: '4' },
  { rank: '5', points: '3' },
  { rank: '6', points: '2' },
  { rank: '7', points: '1' },
  { rank: '8', points: '1' },
]

export default function SchemeForm({ onCreated }: { onCreated: (s: ScoringScheme) => void }) {
  const [name, setName] = useState('')
  const [game, setGame] = useState('BGMI')
  const [perFinish, setPerFinish] = useState('1')
  const [rows, setRows] = useState<PlacementRow[]>(DEFAULT_ROWS)
  const [tiebreakers, setTiebreakers] = useState('wins, total_finishes, best_placement')

  const create = useMutation({
    mutationFn: api.createScoringScheme,
    onSuccess: onCreated,
  })

  const updateRow = (i: number, patch: Partial<PlacementRow>) =>
    setRows((rs) => rs.map((r, idx) => (idx === i ? { ...r, ...patch } : r)))

  const submit = () => {
    const placement_points: Record<string, number> = {}
    for (const r of rows) {
      if (r.rank.trim() === '') continue
      placement_points[r.rank.trim()] = Number(r.points) || 0
    }
    create.mutate({
      name: name.trim(),
      game: game.trim(),
      placement_points,
      points_per_finish: Number(perFinish) || 0,
      tiebreakers: tiebreakers.split(',').map((t) => t.trim()).filter(Boolean),
    })
  }

  return (
    <div className="stack-sm">
      <label className="field">
        <span>Name</span>
        <input value={name} onChange={(e) => setName(e.target.value)} placeholder="My Custom Scheme" />
      </label>
      <label className="field">
        <span>Game</span>
        <input value={game} onChange={(e) => setGame(e.target.value)} />
      </label>
      <label className="field">
        <span>Points per finish</span>
        <input
          type="number"
          value={perFinish}
          onChange={(e) => setPerFinish(e.target.value)}
          style={{ maxWidth: 100 }}
        />
      </label>

      <div className="field">
        <span>Placement points (rank → points)</span>
        <div className="placement-grid">
          {rows.map((r, i) => (
            <div key={i} className="placement-row">
              <input
                aria-label="rank"
                value={r.rank}
                onChange={(e) => updateRow(i, { rank: e.target.value.replace(/\D/g, '') })}
                style={{ width: 56 }}
              />
              <span className="muted">→</span>
              <input
                aria-label="points"
                type="number"
                value={r.points}
                onChange={(e) => updateRow(i, { points: e.target.value })}
                style={{ width: 72 }}
              />
              <button className="link" onClick={() => setRows((rs) => rs.filter((_, idx) => idx !== i))}>
                ✕
              </button>
            </div>
          ))}
        </div>
        <button className="ghost" onClick={() => setRows((rs) => [...rs, { rank: '', points: '0' }])}>
          + Add rank
        </button>
      </div>

      <label className="field">
        <span>Tiebreakers (in order, comma-separated)</span>
        <input value={tiebreakers} onChange={(e) => setTiebreakers(e.target.value)} />
      </label>

      <div className="row">
        <button className="primary" disabled={!name.trim() || create.isPending} onClick={submit}>
          {create.isPending ? 'Saving…' : 'Save scheme'}
        </button>
      </div>
      {create.isError && <p className="error">{(create.error as Error).message}</p>}
    </div>
  )
}
