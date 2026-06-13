export interface ScoringScheme {
  id: number
  name: string
  game: string
  placement_points: Record<string, number>
  points_per_finish: number
  tiebreakers: string[]
  created_at: string
}

export interface Tournament {
  id: number
  name: string
  game: string
  owner_id: string | null
  scoring_scheme_id: number
  created_at: string
}

export interface TournamentDetail extends Tournament {
  scoring_scheme: ScoringScheme
}

export interface Player {
  id: number
  ign: string
  ign_normalized: string
}

export interface Team {
  id: number
  name: string
  tag: string | null
  players: Player[]
}

export interface Roster {
  tournament_id: number
  teams: Team[]
}

export interface ScoringSchemeCreate {
  name: string
  game: string
  placement_points: Record<string, number>
  points_per_finish: number
  tiebreakers: string[]
}

export interface TournamentCreate {
  name: string
  game: string
  scoring_scheme_id: number
}

export interface TeamCreate {
  name: string
  tag?: string | null
  players: { ign: string }[]
}

export interface Match {
  id: number
  tournament_id: number
  match_number: number
  map: string | null
  status: string
  created_at: string
}

export interface MatchUpload {
  id: number
  match_id: number
  image_hash: string
  storage_path: string
  created_at: string
  url: string | null
}

export interface MatchDetail extends Match {
  uploads: MatchUpload[]
}

export interface MatchCreate {
  match_number: number
  map?: string | null
}
