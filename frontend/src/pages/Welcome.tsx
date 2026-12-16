import { useEffect, useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { api, type DeckCard } from '../api'
import { Icon, rgbCss } from '../lib/look'
import { useSession } from '../session'

// Positions for the floating garments (percent of the screen), each with its own drift timing.
const SPOTS = [
  { x: 8, y: 10, r: -10, s: 30, d: 0 },
  { x: 62, y: 6, r: 8, s: 34, d: 1.5 },
  { x: 70, y: 40, r: -6, s: 26, d: 3 },
  { x: 4, y: 44, r: 6, s: 28, d: 0.8 },
  { x: 36, y: 22, r: 3, s: 24, d: 2.2 },
  { x: 40, y: 54, r: -4, s: 22, d: 4 },
]

export default function Welcome() {
  const { setUser } = useSession()
  const navigate = useNavigate()
  const [cards, setCards] = useState<DeckCard[]>([])
  const [name, setName] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    api.deck().then(setCards).catch(() => setCards([]))
  }, [])

  async function start(e: FormEvent) {
    e.preventDefault()
    setBusy(true)
    setError(null)
    try {
      const user = await api.createUser(name.trim() || 'me')
      setUser(user)
      navigate('/taste')
    } catch (err) {
      setError((err as Error).message)
      setBusy(false)
    }
  }

  return (
    <div className="relative h-full overflow-hidden bg-ink">
      {cards.slice(0, SPOTS.length).map((c, i) => {
        const s = SPOTS[i]
        return (
          <div
            key={c.id}
            aria-hidden
            className="drift absolute"
            style={{ left: `${s.x}%`, top: `${s.y}%`, width: `${s.s}vmin`, animationDelay: `-${s.d * 2}s`, animationDuration: `${12 + i * 2}s` }}
          >
            <div
              className="rise absolute inset-[-25%] rounded-full blur-3xl"
              style={{ background: rgbCss(c.color_rgb, 0.55), animationDelay: `${i * 0.12}s` }}
            />
            <img
              src={c.image_url}
              alt=""
              className="rise relative w-full drop-shadow-[0_24px_30px_rgba(0,0,0,.5)]"
              style={{ transform: `rotate(${s.r}deg)`, animationDelay: `${0.2 + i * 0.12}s` }}
            />
          </div>
        )
      })}

      <div className="absolute inset-x-0 bottom-0 bg-gradient-to-t from-ink via-ink/85 to-transparent px-6 pb-10 pt-40">
        <div className="mx-auto max-w-[520px]">
          <h1 className="serif rise text-[18vmin] leading-[0.85] italic sm:text-8xl" style={{ animationDelay: '0.6s' }}>
            wear
            <br />
            what you are
          </h1>
          <form onSubmit={start} className="rise mt-8 flex items-center gap-3" style={{ animationDelay: '0.8s' }}>
            <label className="sr-only" htmlFor="name">
              你的名字
            </label>
            <input
              id="name"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="你的名字"
              maxLength={80}
              className="h-14 min-w-0 flex-1 rounded-full border border-bone/30 bg-transparent px-6 text-lg outline-none placeholder:text-bone/40 focus:border-bone"
            />
            <button type="submit" disabled={busy} aria-label="开始" className="orb-solid !h-14 !w-14 bg-bone text-ink">
              <Icon.Right size={22} />
            </button>
          </form>
          {error && <p className="mt-3 text-sm text-[#E4572E]">{error}</p>}
        </div>
      </div>
    </div>
  )
}
