import type {
  ExtractResponse,
  Match,
  MatchCreate,
  MatchDetail,
  MatchUpload,
  MatchTable,
  Review,
  ResultsPatch,
  Standings,
  Roster,
  ScoringScheme,
  ScoringSchemeCreate,
  Team,
  TeamCreate,
  TournamentCreate,
  TournamentDetail,
} from './types'
import { accessToken } from './supabase'

// In dev, vite proxies /api -> http://localhost:8000 (see vite.config.ts).
const BASE = import.meta.env.VITE_API_BASE ?? '/api'

export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

async function authHeader(): Promise<Record<string, string>> {
  const token = await accessToken()
  return token ? { Authorization: `Bearer ${token}` } : {}
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    ...init,
    headers: {
      'Content-Type': 'application/json',
      ...(await authHeader()),
      ...(init?.headers ?? {}),
    },
  })
  if (!res.ok) {
    let detail = `HTTP ${res.status}`
    try {
      const body = await res.json()
      if (body?.detail) detail = typeof body.detail === 'string' ? body.detail : JSON.stringify(body.detail)
    } catch {
      /* non-JSON error body */
    }
    throw new ApiError(res.status, detail)
  }
  if (res.status === 204) return undefined as T
  return res.json() as Promise<T>
}

export const api = {
  health: () => request<{ status: string }>('/health'),

  listScoringSchemes: () => request<ScoringScheme[]>('/scoring-schemes'),
  createScoringScheme: (payload: ScoringSchemeCreate) =>
    request<ScoringScheme>('/scoring-schemes', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  getTournament: (id: number) => request<TournamentDetail>(`/tournaments/${id}`),
  createTournament: (payload: TournamentCreate) =>
    request<TournamentDetail>('/tournaments', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  getRoster: (tournamentId: number) => request<Roster>(`/tournaments/${tournamentId}/roster`),
  addTeam: (tournamentId: number, payload: TeamCreate) =>
    request<Team>(`/tournaments/${tournamentId}/teams`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  listMatches: (tournamentId: number) =>
    request<Match[]>(`/tournaments/${tournamentId}/matches`),
  createMatch: (tournamentId: number, payload: MatchCreate) =>
    request<Match>(`/tournaments/${tournamentId}/matches`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  getMatch: (matchId: number) => request<MatchDetail>(`/matches/${matchId}`),
  extractMatch: (matchId: number) =>
    request<ExtractResponse>(`/matches/${matchId}/extract`, { method: 'POST' }),

  getReview: (matchId: number) => request<Review>(`/matches/${matchId}/review`),
  patchResults: (matchId: number, payload: ResultsPatch) =>
    request<Review>(`/matches/${matchId}/results`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
  confirmMatch: (matchId: number) =>
    request<Review>(`/matches/${matchId}/confirm`, { method: 'POST' }),
  reopenMatch: (matchId: number) =>
    request<Review>(`/matches/${matchId}/reopen`, { method: 'POST' }),

  getMatchTable: (matchId: number) => request<MatchTable>(`/matches/${matchId}/table`),
  getStandings: (tournamentId: number) =>
    request<Standings>(`/tournaments/${tournamentId}/standings`),

  // Authenticated file download (exports can't use a plain <a href> + Bearer).
  downloadStandings: async (tournamentId: number, fmt: 'csv' | 'png'): Promise<Blob> => {
    const res = await fetch(`${BASE}/tournaments/${tournamentId}/standings/export.${fmt}`, {
      headers: await authHeader(),
    })
    if (!res.ok) throw new ApiError(res.status, `Export failed (HTTP ${res.status})`)
    return res.blob()
  },

  // Multipart upload — must NOT set Content-Type (browser sets the boundary).
  uploadScreenshot: async (matchId: number, file: File): Promise<MatchUpload> => {
    const form = new FormData()
    form.append('file', file)
    const res = await fetch(`${BASE}/matches/${matchId}/uploads`, {
      method: 'POST',
      body: form,
      headers: await authHeader(),
    })
    if (!res.ok) {
      let detail = `HTTP ${res.status}`
      try {
        const body = await res.json()
        if (body?.detail) detail = typeof body.detail === 'string' ? body.detail : JSON.stringify(body.detail)
      } catch {
        /* ignore */
      }
      throw new ApiError(res.status, detail)
    }
    return res.json() as Promise<MatchUpload>
  },
}
