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

export interface ExtractedPlayer {
  ign: string
  finishes: number | null
}

export interface ExtractedSquad {
  placement: number
  players: ExtractedPlayer[]
}

export interface UploadExtraction {
  upload_id: number
  image_hash: string
  squads: ExtractedSquad[] | null
  error: string | null
}

export interface ExtractResponse {
  match_id: number
  results: UploadExtraction[]
}

export interface ReviewPlayer {
  player_result_id: number
  ign_raw: string
  finishes: number | null
  player_id: number | null
  matched: boolean
  match_confidence: number | null
  finishes_missing: boolean
}

export interface ReviewSquad {
  squad_result_id: number
  placement: number
  team_id: number | null
  team_name: string | null
  team_finishes: number
  placement_points: number
  finish_points: number
  total_points: number
  match_confidence: number | null
  confirmed: boolean
  needs_review: boolean
  flags: string[]
  players: ReviewPlayer[]
}

export interface PlacementConflict {
  placement: number
  variants: { upload_id: number; players: ExtractedPlayer[] }[]
}

export interface ReviewSummary {
  squads: number
  unmatched: number
  low_confidence: number
  missing_finishes: number
  conflicts: number
}

export interface Review {
  match_id: number
  status: string
  squads: ReviewSquad[]
  conflicts: PlacementConflict[]
  summary: ReviewSummary
}

export interface MatchTableRow {
  placement: number
  team_id: number | null
  team_name: string | null
  team_finishes: number
  placement_points: number
  finish_points: number
  total_points: number
}

export interface MatchTable {
  match_id: number
  match_number: number
  map: string | null
  status: string
  rows: MatchTableRow[]
}

export interface StandingRow {
  rank: number
  team_id: number
  team_name: string
  matches_played: number
  total_points: number
  placement_points: number
  finish_points: number
  total_finishes: number
  wins: number
  best_placement: number
}

export interface Standings {
  tournament_id: number
  scoring_scheme: string
  tiebreakers: string[]
  matches_counted: number
  rows: StandingRow[]
}

export interface ResultsPatch {
  squads: {
    squad_result_id: number
    team_id?: number | null
    placement?: number
    players?: {
      player_result_id: number
      ign_raw?: string
      finishes?: number | null
      player_id?: number | null
    }[]
  }[]
}
