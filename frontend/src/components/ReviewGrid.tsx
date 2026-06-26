import { useEffect, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, ApiError } from '../lib/api'
import type { Review, ResultsPatch } from '../lib/types'

interface PlayerEdit {
  ign_raw: string
  finishes: string // '' means unreadable (null)
}
interface SquadEdit {
  team_id: number | null
  players: Record<number, PlayerEdit>
}
type Edits = Record<number, SquadEdit>

function editsFromReview(review: Review): Edits {
  const e: Edits = {}
  for (const sq of review.squads) {
    e[sq.squad_result_id] = {
      team_id: sq.team_id,
      players: Object.fromEntries(
        sq.players.map((p) => [
          p.player_result_id,
          { ign_raw: p.ign_raw, finishes: p.finishes === null ? '' : String(p.finishes) },
        ]),
      ),
    }
  }
  return e
}

export default function ReviewGrid({
  matchId,
  tournamentId,
}: {
  matchId: number
  tournamentId: number
}) {
  const queryClient = useQueryClient()
  const reviewQuery = useQuery({ queryKey: ['review', matchId], queryFn: () => api.getReview(matchId) })
  const rosterQuery = useQuery({ queryKey: ['roster', tournamentId], queryFn: () => api.getRoster(tournamentId) })

  const [edits, setEdits] = useState<Edits>({})
  useEffect(() => {
    if (reviewQuery.data) setEdits(editsFromReview(reviewQuery.data))
  }, [reviewQuery.data])

  const save = useMutation({
    mutationFn: (payload: ResultsPatch) => api.patchResults(matchId, payload),
    onSuccess: (data) => queryClient.setQueryData(['review', matchId], data),
  })
  const confirm = useMutation({
    mutationFn: () => api.confirmMatch(matchId),
    onSuccess: (data) => {
      queryClient.setQueryData(['review', matchId], data)
      queryClient.invalidateQueries({ queryKey: ['match', matchId] })
      queryClient.invalidateQueries({ queryKey: ['match-table', matchId] })
      // Standings are recomputed from confirmed matches on read.
      queryClient.invalidateQueries({ queryKey: ['standings'] })
    },
  })

  if (reviewQuery.isLoading) return <section className="card"><p className="muted">Loading review…</p></section>
  if (reviewQuery.isError) {
    const err = reviewQuery.error
    if (err instanceof ApiError && err.status === 404)
      return null
    return <section className="card"><p className="error">{(err as Error).message}</p></section>
  }

  const review = reviewQuery.data!
  const teams = rosterQuery.data?.teams ?? []
  const locked = review.status === 'confirmed'
  const reopened = review.status === 'reopened'

  if (review.squads.length === 0 && review.conflicts.length === 0) {
    return (
      <section className="card">
        <h2>Review &amp; confirm</h2>
        <p className="muted">No draft results yet. Upload screenshots and click “Extract with AI”.</p>
      </section>
    )
  }

  // dirty if any local edit differs from server
  const dirty = review.squads.some((sq) => {
    const e = edits[sq.squad_result_id]
    if (!e) return false
    if (e.team_id !== sq.team_id) return true
    return sq.players.some((p) => {
      const pe = e.players[p.player_result_id]
      if (!pe) return false
      const serverFin = p.finishes === null ? '' : String(p.finishes)
      return pe.ign_raw !== p.ign_raw || pe.finishes !== serverFin
    })
  })

  function setSquadTeam(squadId: number, teamId: number | null) {
    setEdits((prev) => ({ ...prev, [squadId]: { ...prev[squadId], team_id: teamId } }))
  }
  function setPlayer(squadId: number, prId: number, patch: Partial<PlayerEdit>) {
    setEdits((prev) => ({
      ...prev,
      [squadId]: {
        ...prev[squadId],
        players: { ...prev[squadId].players, [prId]: { ...prev[squadId].players[prId], ...patch } },
      },
    }))
  }

  function buildPatch(): ResultsPatch {
    return {
      squads: review.squads.map((sq) => {
        const e = edits[sq.squad_result_id]
        return {
          squad_result_id: sq.squad_result_id,
          team_id: e.team_id,
          players: sq.players.map((p) => {
            const pe = e.players[p.player_result_id]
            const finishes = pe.finishes.trim() === '' ? null : Number(pe.finishes)
            return { player_result_id: p.player_result_id, ign_raw: pe.ign_raw, finishes }
          }),
        }
      }),
    }
  }

  async function saveAndConfirm() {
    try {
      if (dirty) await save.mutateAsync(buildPatch())
      await confirm.mutateAsync()
    } catch {
      /* errors surfaced via save.isError / confirm.isError */
    }
  }

  const s = review.summary

  return (
    <section className="card">
      <div className="row" style={{ justifyContent: 'space-between' }}>
        <h2 style={{ margin: 0 }}>Review &amp; confirm</h2>
        <span className={`pill ${review.status}`}>{review.status}</span>
      </div>

      <div className="chips">
        <span className="chip">{s.squads} squads</span>
        {s.unmatched > 0 && <span className="chip warn">{s.unmatched} unmatched</span>}
        {s.low_confidence > 0 && <span className="chip warn">{s.low_confidence} low-confidence</span>}
        {s.missing_finishes > 0 && <span className="chip warn">{s.missing_finishes} missing finishes</span>}
        {s.conflicts > 0 && <span className="chip bad">{s.conflicts} conflicts</span>}
        {s.unmatched === 0 && s.low_confidence === 0 && s.conflicts === 0 && (
          <span className="chip ok">looks clean</span>
        )}
      </div>

      {review.conflicts.length > 0 && (
        <div className="conflict-box">
          <strong>⚠ Cross-screenshot conflicts</strong>
          <p className="hint" style={{ marginTop: 4 }}>
            Uploads disagree on these placements. Re-upload a clearer screenshot or edit the
            extraction — they have no draft row until resolved.
          </p>
          {review.conflicts.map((c) => (
            <div key={c.placement} className="conflict">
              <div className="squad-place">#{c.placement}</div>
              <div>
                {c.variants.map((v) => (
                  <div key={v.upload_id} className="muted" style={{ fontSize: 12 }}>
                    upload #{v.upload_id}: {v.players.map((p) => `${p.ign} (${p.finishes ?? '—'})`).join(', ')}
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>
      )}

      <div className="review-grid">
        {review.squads.map((sq) => {
          const e = edits[sq.squad_result_id]
          if (!e) return null
          return (
            <div key={sq.squad_result_id} className={`rsquad ${sq.needs_review ? 'flagged' : ''}`}>
              <div className="rsquad-head">
                <span className="squad-place">#{sq.placement}</span>
                <select
                  value={e.team_id ?? ''}
                  disabled={locked}
                  onChange={(ev) => setSquadTeam(sq.squad_result_id, ev.target.value ? Number(ev.target.value) : null)}
                  className={sq.team_id === null ? 'needs' : ''}
                >
                  <option value="">— Unassigned —</option>
                  {teams.map((t) => (
                    <option key={t.id} value={t.id}>{t.name}</option>
                  ))}
                </select>
                <span className="conf" title="match confidence">
                  {sq.match_confidence !== null ? `${Math.round(sq.match_confidence * 100)}%` : '—'}
                </span>
                <span className="rtotal" title="placement + finish points">
                  {sq.placement_points} + {sq.finish_points} = <strong>{sq.total_points}</strong>
                </span>
              </div>

              {sq.flags.length > 0 && (
                <div className="flagrow">
                  {sq.flags.map((f) => <span key={f} className="flag">{f.replace(/_/g, ' ')}</span>)}
                </div>
              )}

              <div className="rplayers">
                {sq.players.map((p) => {
                  const pe = e.players[p.player_result_id]
                  return (
                    <div key={p.player_result_id} className="rplayer">
                      <input
                        className={`ign-in ${p.matched ? '' : 'unmatched'}`}
                        value={pe.ign_raw}
                        disabled={locked}
                        onChange={(ev) => setPlayer(sq.squad_result_id, p.player_result_id, { ign_raw: ev.target.value })}
                        title={p.matched ? `matched (${Math.round((p.match_confidence ?? 0) * 100)}%)` : 'no roster match'}
                      />
                      <input
                        className={`fin-in ${p.finishes_missing ? 'missing' : ''}`}
                        value={pe.finishes}
                        disabled={locked}
                        inputMode="numeric"
                        placeholder="—"
                        onChange={(ev) =>
                          setPlayer(sq.squad_result_id, p.player_result_id, {
                            finishes: ev.target.value.replace(/[^0-9]/g, ''),
                          })
                        }
                        title="finishes (blank = unreadable)"
                      />
                    </div>
                  )
                })}
              </div>
            </div>
          )
        })}
      </div>

      {!locked && (
        <div className="row" style={{ marginTop: 16 }}>
          <button className="ghost" disabled={!dirty || save.isPending} onClick={() => save.mutate(buildPatch())}>
            {save.isPending ? 'Saving…' : 'Save edits'}
          </button>
          <button
            className="primary"
            disabled={save.isPending || confirm.isPending}
            onClick={saveAndConfirm}
            title="Save any edits, re-validate, and lock"
          >
            {confirm.isPending || save.isPending
              ? 'Saving…'
              : reopened
                ? 'Save & re-confirm'
                : 'Confirm match'}
          </button>
          {save.isError && <span className="error">{(save.error as Error).message}</span>}
          {confirm.isError && <span className="error">{(confirm.error as Error).message}</span>}
        </div>
      )}
      {locked && (
        <p className="hint" style={{ marginTop: 12 }}>
          ✓ Confirmed — standings recomputed. This match counts toward standings.
        </p>
      )}
    </section>
  )
}
