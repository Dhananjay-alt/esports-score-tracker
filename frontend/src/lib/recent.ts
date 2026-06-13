// There is no "list tournaments" endpoint in the API surface, so the home page
// remembers recently opened/created tournaments locally for convenience.

export interface RecentTournament {
  id: number
  name: string
}

const KEY = 'recentTournaments'
const MAX = 8

export function getRecent(): RecentTournament[] {
  try {
    return JSON.parse(localStorage.getItem(KEY) ?? '[]')
  } catch {
    return []
  }
}

export function rememberTournament(t: RecentTournament): void {
  const existing = getRecent().filter((x) => x.id !== t.id)
  const next = [t, ...existing].slice(0, MAX)
  localStorage.setItem(KEY, JSON.stringify(next))
}
