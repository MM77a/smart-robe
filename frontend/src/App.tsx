import { NavLink, Navigate, Route, Routes } from 'react-router-dom'
import { ErrorNote, Spinner } from './components/ui'
import Insights from './pages/Insights'
import Quiz from './pages/Quiz'
import Today from './pages/Today'
import TryOn from './pages/TryOn'
import Wardrobe from './pages/Wardrobe'
import Welcome from './pages/Welcome'
import { SessionProvider, useSession } from './session'

const NAV = [
  ['/', 'Today'],
  ['/wardrobe', 'Wardrobe'],
  ['/try-on', 'Try on'],
  ['/insights', 'Impact'],
  ['/quiz', 'Style profile'],
] as const

function Shell() {
  const { user, loading, error, health, signOut } = useSession()

  if (loading) {
    return (
      <div className="grid min-h-screen place-items-center">
        <Spinner label="Opening your wardrobe…" />
      </div>
    )
  }
  if (error) {
    return (
      <div className="mx-auto max-w-xl p-10">
        <ErrorNote>{error}</ErrorNote>
      </div>
    )
  }
  if (!user) return <Welcome />

  return (
    <div className="min-h-screen">
      <nav className="sticky top-0 z-20 border-b border-line bg-paper/90 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center gap-6 px-5 py-3">
          <span className="font-display text-xl">Smart-Robe</span>
          <div className="flex flex-1 gap-1 overflow-x-auto">
            {NAV.map(([to, label]) => (
              <NavLink
                key={to}
                to={to}
                end={to === '/'}
                className={({ isActive }) =>
                  `whitespace-nowrap rounded-full px-3 py-1.5 text-sm ${isActive ? 'bg-forest text-paper' : 'text-muted hover:text-ink'}`
                }
              >
                {label}
              </NavLink>
            ))}
          </div>
          <button className="text-sm text-muted hover:text-ink" onClick={signOut} title={`Profile id: ${user.id}`}>
            {user.name} · switch
          </button>
        </div>
      </nav>
      <main className="mx-auto max-w-6xl px-5 py-10">
        <Routes>
          <Route path="/" element={user.quiz ? <Today /> : <Navigate to="/quiz" replace />} />
          <Route path="/quiz" element={<Quiz />} />
          <Route path="/wardrobe" element={<Wardrobe />} />
          <Route path="/try-on" element={<TryOn />} />
          <Route path="/insights" element={<Insights />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
      {health && (
        <footer className="mx-auto max-w-6xl px-5 pb-8 text-xs text-muted">
          Models: {health.embedder === 'clip' ? 'CLIP ViT-B/32' : 'colour features (CLIP not installed)'} · segmentation{' '}
          {health.segmenter} · try-on {health.tryon}
        </footer>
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
