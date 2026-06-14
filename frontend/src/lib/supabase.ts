import { createClient } from '@supabase/supabase-js'

const url = import.meta.env.VITE_SUPABASE_URL
const anonKey = import.meta.env.VITE_SUPABASE_ANON_KEY

if (!url || !anonKey) {
  // Surface misconfig early rather than failing cryptically on first request.
  console.error('Missing VITE_SUPABASE_URL / VITE_SUPABASE_ANON_KEY — see frontend/.env.example')
}

export const supabase = createClient(url ?? '', anonKey ?? '')

export async function accessToken(): Promise<string | null> {
  const { data } = await supabase.auth.getSession()
  return data.session?.access_token ?? null
}
