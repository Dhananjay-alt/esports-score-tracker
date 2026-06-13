import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '../lib/api'
import { getRecent, rememberTournament } from '../lib/recent'
import SchemeForm from '../components/SchemeForm'

export default function HomePage() {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const recent = getRecent()

  const schemesQuery = useQuery({
    queryKey: ['scoring-schemes'],
    queryFn: api.listScoringSchemes,
  })

  const [name, setName] = useState('')
  const [game, setGame] = useState('BGMI')
  const [schemeId, setSchemeId] = useState<number | ''>('')
  const [showSchemeForm, setShowSchemeForm] = useState(false)

  const createTournament = useMutation({
    mutationFn: api.createTournament,
    onSuccess: (t) => {
      rememberTournament({ id: t.id, name: t.name })
      navigate(`/tournaments/${t.id}`)
    },
  })

  const schemes = schemesQuery.data ?? []
  const effectiveSchemeId = schemeId === '' ? schemes[0]?.id : schemeId
  const canCreate = name.trim() && game.trim() && effectiveSchemeId

  return (
    <div className="stack">
      <section className="card">
        <h2>New tournament</h2>

        <label className="field">
          <span>Name</span>
          <input value={name} onChange={(e) => setName(e.target.value)} placeholder="Summer Showdown" />
        </label>

        <label className="field">
          <span>Game</span>
          <input value={game} onChange={(e) => setGame(e.target.value)} />
        </label>

        <label className="field">
          <span>Scoring scheme</span>
          {schemesQuery.isLoading ? (
            <span className="muted">Loading schemes…</span>
          ) : schemes.length === 0 ? (
            <span className="muted">No schemes yet — create one below.</span>
          ) : (
            <select
              value={effectiveSchemeId ?? ''}
              onChange={(e) => setSchemeId(Number(e.target.value))}
            >
              {schemes.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name} ({s.game})
                </option>
              ))}
            </select>
          )}
        </label>

        <div className="row">
          <button
            className="primary"
            disabled={!canCreate || createTournament.isPending}
            onClick={() =>
              createTournament.mutate({
                name: name.trim(),
                game: game.trim(),
                scoring_scheme_id: effectiveSchemeId as number,
              })
            }
          >
            {createTournament.isPending ? 'Creating…' : 'Create tournament'}
          </button>
          <button className="link" onClick={() => setShowSchemeForm((v) => !v)}>
            {showSchemeForm ? 'Hide scheme editor' : '+ New scoring scheme'}
          </button>
        </div>

        {createTournament.isError && (
          <p className="error">{(createTournament.error as Error).message}</p>
        )}
      </section>

      {showSchemeForm && (
        <section className="card">
          <h2>New scoring scheme</h2>
          <SchemeForm
            onCreated={(s) => {
              queryClient.invalidateQueries({ queryKey: ['scoring-schemes'] })
              setSchemeId(s.id)
              setShowSchemeForm(false)
            }}
          />
        </section>
      )}

      <section className="card">
        <h2>Recent tournaments</h2>
        {recent.length === 0 ? (
          <p className="muted">None yet. Create one above, and it'll show up here.</p>
        ) : (
          <ul className="list">
            {recent.map((t) => (
              <li key={t.id}>
                <button className="link" onClick={() => navigate(`/tournaments/${t.id}`)}>
                  {t.name} <span className="muted">#{t.id}</span>
                </button>
              </li>
            ))}
          </ul>
        )}
        <OpenById />
      </section>
    </div>
  )
}

function OpenById() {
  const navigate = useNavigate()
  const [id, setId] = useState('')
  return (
    <div className="row" style={{ marginTop: 12 }}>
      <input
        style={{ maxWidth: 120 }}
        placeholder="ID"
        value={id}
        onChange={(e) => setId(e.target.value.replace(/\D/g, ''))}
      />
      <button className="ghost" disabled={!id} onClick={() => navigate(`/tournaments/${id}`)}>
        Open by ID
      </button>
    </div>
  )
}
