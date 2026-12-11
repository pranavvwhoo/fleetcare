import { createClient } from '@supabase/supabase-js'

const API_BASE = (
  import.meta.env.VITE_API_BASE_URL
  || (import.meta.env.PROD ? '/api/v1' : 'http://localhost:8000/api/v1')
).replace(/\/$/, '')
const supabaseUrl = import.meta.env.VITE_SUPABASE_URL
const publishableKey = import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY

export const isSupabaseConfigured = Boolean(supabaseUrl && publishableKey)

const supabase = isSupabaseConfigured
  ? createClient(supabaseUrl, publishableKey, {
      auth: {
        autoRefreshToken: true,
        detectSessionInUrl: true,
        persistSession: true,
      },
    })
  : null

export async function getSession() {
  if (!supabase) return null
  const { data, error } = await supabase.auth.getSession()
  if (error) throw error
  return data.session
}

export function onAuthStateChange(callback) {
  if (!supabase) return () => {}
  const { data } = supabase.auth.onAuthStateChange((_event, session) => {
    callback(session)
  })
  return () => data.subscription.unsubscribe()
}

export async function signIn(email, password) {
  if (!supabase) throw new Error('Set VITE_SUPABASE_URL and VITE_SUPABASE_PUBLISHABLE_KEY in .env.')
  const { data, error } = await supabase.auth.signInWithPassword({ email, password })
  if (error) throw error
  return data.session
}

export async function signOut() {
  if (!supabase) return
  const { error } = await supabase.auth.signOut()
  if (error) throw error
}

async function send(path, options, accessToken) {
  const headers = {
    Accept: 'application/json',
    ...(options.body ? { 'Content-Type': 'application/json' } : {}),
    ...(accessToken ? { Authorization: `Bearer ${accessToken}` } : {}),
  }
  const response = await fetch(`${API_BASE}/${path.replace(/^\//, '')}`, {
    ...options,
    headers: { ...headers, ...options.headers },
    body: options.body && typeof options.body !== 'string' ? JSON.stringify(options.body) : options.body,
  })
  const payload = response.status === 204 ? null : await response.json().catch(() => null)
  if (!response.ok) {
    const message = payload?.detail || Object.entries(payload || {}).map(([key, value]) => `${key}: ${Array.isArray(value) ? value.join(', ') : value}`).join(' · ') || `Request failed (${response.status})`
    const error = new Error(message)
    error.status = response.status
    throw error
  }
  return payload
}

function waitBeforeRetry(milliseconds, signal) {
  return new Promise((resolve, reject) => {
    if (signal?.aborted) {
      const error = new Error('Request was cancelled.')
      error.name = 'AbortError'
      reject(error)
      return
    }
    const timer = window.setTimeout(() => {
      signal?.removeEventListener('abort', cancel)
      resolve()
    }, milliseconds)
    const cancel = () => {
      window.clearTimeout(timer)
      signal?.removeEventListener('abort', cancel)
      const error = new Error('Request was cancelled.')
      error.name = 'AbortError'
      reject(error)
    }
    signal?.addEventListener('abort', cancel, { once: true })
  })
}

async function sendWithRetry(path, options, accessToken) {
  const method = (options.method || 'GET').toUpperCase()
  let attempt = 0
  while (true) {
    try {
      return await send(path, options, accessToken)
    } catch (error) {
      const canRetry = method === 'GET' && [502, 503, 504].includes(error.status) && attempt < 2
      if (!canRetry) throw error
      await waitBeforeRetry(350 * (2 ** attempt), options.signal)
      attempt += 1
    }
  }
}

export async function apiRequest(path, options = {}) {
  const { auth = true, ...requestOptions } = options
  const session = auth ? await getSession() : null
  if (auth && !session?.access_token) throw new Error('Please sign in again.')
  try {
    return await sendWithRetry(path, requestOptions, session?.access_token)
  } catch (error) {
    if (!auth || error.status !== 401 || !supabase) throw error
    const { data, error: refreshError } = await supabase.auth.refreshSession()
    if (refreshError || !data.session?.access_token) {
      await supabase.auth.signOut()
      throw refreshError || error
    }
    return sendWithRetry(path, requestOptions, data.session.access_token)
  }
}
