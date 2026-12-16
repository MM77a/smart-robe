import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from 'react'
import { api, type Health, type Meta, type User } from './api'

const KEY = 'smartrobe.userId'

interface Session {
  user: User | null
  meta: Meta | null
  health: Health | null
  loading: boolean
  error: string | null
  setUser: (u: User | null) => void
  signOut: () => void
}

const Ctx = createContext<Session | null>(null)

export function SessionProvider({ children }: { children: ReactNode }) {
  const [user, setUserState] = useState<User | null>(null)
  const [meta, setMeta] = useState<Meta | null>(null)
  const [health, setHealth] = useState<Health | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    // ?profile=<id> opens an existing profile (the demo seed script prints such a link)
    const fromUrl = new URLSearchParams(window.location.search).get('profile')
    if (fromUrl) {
      localStorage.setItem(KEY, fromUrl)
      window.history.replaceState(null, '', window.location.pathname)
    }
    const id = localStorage.getItem(KEY)
    Promise.all([api.meta(), api.health(), id ? api.getUser(id).catch(() => null) : Promise.resolve(null)])
      .then(([m, h, u]) => {
        setMeta(m)
        setHealth(h)
        setUserState(u)
        if (!u) localStorage.removeItem(KEY)
      })
      .catch((e: Error) => setError(`Cannot reach the Smart-Robe API (${e.message}). Is the backend running?`))
      .finally(() => setLoading(false))
  }, [])

  const setUser = useCallback((u: User | null) => {
    setUserState(u)
    if (u) localStorage.setItem(KEY, u.id)
    else localStorage.removeItem(KEY)
  }, [])

  return (
    <Ctx.Provider value={{ user, meta, health, loading, error, setUser, signOut: () => setUser(null) }}>
      {children}
    </Ctx.Provider>
  )
}

export function useSession(): Session {
  const s = useContext(Ctx)
  if (!s) throw new Error('useSession outside SessionProvider')
  return s
}

/** The signed-in user; only call inside routes that require one. */
export function useUser(): User {
  const { user } = useSession()
  if (!user) throw new Error('No user')
  return user
}
