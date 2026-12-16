import { NavLink, Navigate, Route, Routes, useLocation } from 'react-router-dom'
import { Pulse } from './lib/look'
import Closet from './pages/Closet'
import Dna from './pages/Dna'
import Taste from './pages/Taste'
import Today from './pages/Today'
import TryOn from './pages/TryOn'
import Welcome from './pages/Welcome'
import { SessionProvider, useSession } from './session'

const TABS = [
  {
    to: '/',
    label: '今日',
    icon: (
      <svg viewBox="0 0 24 24" width="24" height="24" aria-hidden fill="none" stroke="currentColor" strokeWidth="1.6">
        <circle cx="12" cy="12" r="5" />
        <path d="M3 18c3-2 6-2 9 0s6 2 9 0" />
      </svg>
    ),
  },
  {
    to: '/closet',
    label: '衣橱',
    icon: (
      <svg viewBox="0 0 24 24" width="24" height="24" aria-hidden fill="none" stroke="currentColor" strokeWidth="1.6">
        <rect x="4" y="4" width="7" height="7" rx="2" />
        <rect x="13" y="4" width="7" height="7" rx="2" />
        <rect x="4" y="13" width="7" height="7" rx="2" />
        <rect x="13" y="13" width="7" height="7" rx="2" />
      </svg>
    ),
  },
  {
    to: '/dna',
    label: '风格',
    icon: (
      <svg viewBox="0 0 24 24" width="24" height="24" aria-hidden fill="none" stroke="currentColor" strokeWidth="1.6">
        {[0, 72, 144, 216, 288].map((r) => (
          <path key={r} d="M12 12C14 9 14 5 12 2 10 5 10 9 12 12Z" transform={`rotate(${r} 12 12)`} />
        ))}
      </svg>
    ),
  },
  {
    to: '/try-on',
    label: '试穿',
    icon: (
      <svg viewBox="0 0 24 24" width="24" height="24" aria-hidden fill="none" stroke="currentColor" strokeWidth="1.6">
        <path d="M12 5a2 2 0 1 1 2 2c-1.4.4-2 1-2 2L3 16h18l-9-7" />
        <path d="M6 20h12" />
      </svg>
    ),
  },
] as const

function Shell() {
  const { user, loading, error } = useSession()
  const { pathname } = useLocation()

  if (loading) {
    return (
      <div className="grid h-full place-items-center">
        <Pulse />
      </div>
    )
  }
  if (error) {
    return (
      <div className="grid h-full place-items-center p-8 text-center">
        <div className="max-w-sm">
          <p className="serif mb-3 text-4xl italic">offline</p>
          <p className="text-sm text-bone/70">{error}</p>
        </div>
      </div>
    )
  }
  if (!user) return <Welcome />

  return (
    <div className="h-full">
      <main className="h-full overflow-y-auto">
        <Routes>
          <Route path="/" element={<Today />} />
          <Route path="/taste" element={<Taste />} />
          <Route path="/dna" element={<Dna />} />
          <Route path="/closet" element={<Closet />} />
          <Route path="/try-on" element={<TryOn />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
      {pathname !== '/taste' && (
        <nav
          aria-label="主导航"
          className="fixed inset-x-0 bottom-4 z-30 mx-auto flex w-fit gap-1 rounded-full bg-ink/80 p-1.5 text-bone shadow-2xl ring-1 ring-bone/10 backdrop-blur-md"
        >
          {TABS.map((t) => (
            <NavLink
              key={t.to}
              to={t.to}
              end={t.to === '/'}
              aria-label={t.label}
              className={({ isActive }) =>
                `flex h-12 items-center gap-2 rounded-full px-4 text-sm transition-all duration-300 ${
                  isActive ? 'bg-bone text-ink' : 'text-bone/70 hover:text-bone'
                }`
              }
            >
              {({ isActive }) => (
                <>
                  {t.icon}
                  {isActive && <span>{t.label}</span>}
                </>
              )}
            </NavLink>
          ))}
        </nav>
      )}
    </div>
  )
}

export default function App() {
  return (
    <SessionProvider>
      <Shell />
    </SessionProvider>
  )
}
