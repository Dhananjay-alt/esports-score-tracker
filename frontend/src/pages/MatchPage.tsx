import { useRef, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, ApiError } from '../lib/api'
import ReviewGrid from '../components/ReviewGrid'

interface UploadFeedback {
  name: string
  status: 'uploading' | 'ok' | 'duplicate' | 'error'
  message?: string
}

export default function MatchPage() {
  const { id, matchId } = useParams()
  const tournamentId = Number(id)
  const mid = Number(matchId)
  const queryClient = useQueryClient()

  const matchQuery = useQuery({
    queryKey: ['match', mid],
    queryFn: () => api.getMatch(mid),
    enabled: Number.isFinite(mid),
  })

  const [dragOver, setDragOver] = useState(false)
  const [feedback, setFeedback] = useState<UploadFeedback[]>([])
  const [busy, setBusy] = useState(false)
  const inputRef = useRef<HTMLInputElement>(null)

  const extract = useMutation({
    mutationFn: () => api.extractMatch(mid),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['review', mid] }),
  })

  const confirmed = matchQuery.data?.status === 'confirmed'
  const tableQuery = useQuery({
    queryKey: ['match-table', mid],
    queryFn: () => api.getMatchTable(mid),
    enabled: Number.isFinite(mid) && confirmed,
  })

  const reopen = useMutation({
    mutationFn: () => api.reopenMatch(mid),
    onSuccess: (review) => {
      queryClient.setQueryData(['review', mid], review)
      queryClient.invalidateQueries({ queryKey: ['match', mid] })
    },
  })

  async function handleFiles(files: FileList | null) {
    if (!files || files.length === 0) return
    setBusy(true)
    const items = Array.from(files)
    setFeedback(items.map((f) => ({ name: f.name, status: 'uploading' as const })))

    for (let i = 0; i < items.length; i++) {
      try {
        await api.uploadScreenshot(mid, items[i])
        setFeedback((fb) => fb.map((x, idx) => (idx === i ? { ...x, status: 'ok' } : x)))
      } catch (e) {
        const dup = e instanceof ApiError && e.status === 409
        setFeedback((fb) =>
          fb.map((x, idx) =>
            idx === i
              ? { ...x, status: dup ? 'duplicate' : 'error', message: (e as Error).message }
              : x,
          ),
        )
      }
    }
    await queryClient.invalidateQueries({ queryKey: ['match', mid] })
    setBusy(false)
  }

  if (matchQuery.isLoading) return <p className="muted">Loading match…</p>
  if (matchQuery.isError) {
    const err = matchQuery.error
    const notFound = err instanceof ApiError && err.status === 404
    return (
      <div className="card">
        <p className="error">{notFound ? `Match #${mid} not found.` : (err as Error).message}</p>
        <Link to={`/tournaments/${tournamentId}`} className="link">
          ← Back to tournament
        </Link>
      </div>
    )
  }

  const match = matchQuery.data!
  const uploads = match.uploads

  return (
    <div className="stack">
      <section className="card">
        <Link to={`/tournaments/${tournamentId}`} className="link">
          ← Back to tournament
        </Link>
        <h2 style={{ margin: '8px 0 4px' }}>
          Match #{match.match_number}
          {match.map && <span className="muted"> · {match.map}</span>}
        </h2>
        <span className={`pill ${match.status}`}>{match.status}</span>
      </section>

      <section className="card">
        <h2>Upload ranking screenshots</h2>
        <p className="hint" style={{ marginTop: 0 }}>
          A lobby often spans several scrolled screenshots — upload all of them. PNG / JPG / WEBP,
          up to 10 MB each. Identical images are rejected automatically.
        </p>

        <div
          className={`dropzone ${dragOver ? 'over' : ''}`}
          onDragOver={(e) => {
            e.preventDefault()
            setDragOver(true)
          }}
          onDragLeave={() => setDragOver(false)}
          onDrop={(e) => {
            e.preventDefault()
            setDragOver(false)
            handleFiles(e.dataTransfer.files)
          }}
          onClick={() => inputRef.current?.click()}
          role="button"
          tabIndex={0}
        >
          <input
            ref={inputRef}
            type="file"
            accept="image/png,image/jpeg,image/webp"
            multiple
            hidden
            onChange={(e) => handleFiles(e.target.files)}
          />
          {busy ? 'Uploading…' : 'Drag & drop screenshots here, or click to choose files'}
        </div>

        {feedback.length > 0 && (
          <ul className="upload-feedback">
            {feedback.map((f, i) => (
              <li key={i} className={`fb ${f.status}`}>
                <span className="fb-name">{f.name}</span>
                <span className="fb-status">
                  {f.status === 'uploading' && '⏳ uploading'}
                  {f.status === 'ok' && '✓ added'}
                  {f.status === 'duplicate' && '⊘ duplicate (skipped)'}
                  {f.status === 'error' && `✕ ${f.message ?? 'failed'}`}
                </span>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className="card">
        <h2>
          Uploaded screenshots {uploads.length > 0 && <span className="muted">· {uploads.length}</span>}
        </h2>
        {uploads.length === 0 ? (
          <p className="muted">Nothing uploaded yet.</p>
        ) : (
          <div className="shot-grid">
            {uploads.map((u) => (
              <a key={u.id} href={u.url ?? '#'} target="_blank" rel="noreferrer" className="shot">
                {u.url ? <img src={u.url} alt={`upload ${u.id}`} /> : <div className="shot-missing" />}
                <span className="shot-hash" title={u.image_hash}>
                  {u.image_hash.slice(0, 10)}…
                </span>
              </a>
            ))}
          </div>
        )}

        <div className="row" style={{ marginTop: 16 }}>
          <button
            className="primary"
            disabled={uploads.length === 0 || extract.isPending}
            onClick={() => extract.mutate()}
          >
            {extract.isPending ? 'Extracting…' : 'Extract with AI'}
          </button>
          <span className="hint">
            Reads each screenshot with Groq vision, then builds a scored draft below.
          </span>
        </div>
        {extract.isError && <p className="error">{(extract.error as Error).message}</p>}
      </section>

      <ReviewGrid matchId={mid} tournamentId={tournamentId} />

      {confirmed && tableQuery.data && (
        <section className="card">
          <div className="row" style={{ justifyContent: 'space-between' }}>
            <h2 style={{ margin: 0 }}>Final match table</h2>
            <button className="ghost" disabled={reopen.isPending} onClick={() => reopen.mutate()}>
              {reopen.isPending ? 'Re-opening…' : '✎ Edit match'}
            </button>
          </div>
          <p className="hint" style={{ marginTop: 4 }}>
            Re-open to fix a wrong team, placement, or finishes — standings recompute on save.
          </p>
          <div className="table-wrap">
            <table className="standings">
              <thead>
                <tr>
                  <th>#</th>
                  <th className="left">Team</th>
                  <th>Finishes</th>
                  <th title="placement points">Place pts</th>
                  <th title="finish points">Fin pts</th>
                  <th>Total</th>
                </tr>
              </thead>
              <tbody>
                {tableQuery.data.rows.map((r, i) => (
                  <tr key={i} className={r.placement === 1 ? 'leader' : ''}>
                    <td className="rank">{r.placement}</td>
                    <td className="left team">{r.team_name ?? <span className="muted">Unknown squad</span>}</td>
                    <td>{r.team_finishes}</td>
                    <td>{r.placement_points}</td>
                    <td>{r.finish_points}</td>
                    <td className="total">{r.total_points}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </div>
  )
}
