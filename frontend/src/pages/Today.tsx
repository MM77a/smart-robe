import { useEffect, useMemo, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api, currentWeather, type Item, type Occasion, type Outfit } from '../api'
import { Icon, Pulse, Toast, fieldFrom, inkOn, rgbCss } from '../lib/look'
import { useUser } from '../session'

const OCCASIONS: [Occasion, string][] = [
  ['casual', '日常'],
  ['work', '上班'],
  ['date', '约会'],
  ['formal', '正式'],
  ['sport', '运动'],
]

// Box for each kind of garment in the collage (percent of the stage). Pieces are fitted inside.
const SLOT: Record<string, { x: number; y: number; w: number; h: number; r: number; z: number }> = {
  outerwear: { x: 0, y: 0, w: 54, h: 48, r: -6, z: 1 },
  top: { x: 42, y: 6, w: 54, h: 42, r: 5, z: 2 },
  dress: { x: 18, y: 0, w: 62, h: 74, r: -3, z: 2 },
  bottom: { x: 20, y: 44, w: 48, h: 54, r: -2, z: 1 },
  shoes: { x: 64, y: 78, w: 32, h: 18, r: 8, z: 3 },
}

function Collage({ items }: { items: Item[] }) {
  const placed = useMemo(() => {
    const seen = new Map<string, number>()
    return items.map((it) => {
      const n = seen.get(it.category) ?? 0
      seen.set(it.category, n + 1)
      const s = SLOT[it.category] ?? SLOT.top
      return { it, s: { ...s, x: s.x + n * 6, y: s.y + n * 5 } }
    })
  }, [items])
  return (
    <div className="pointer-events-none relative mx-auto aspect-[4/5] w-full max-w-[440px]">
      {placed.map(({ it, s }, i) => (
        <div
          key={it.id}
          className="rise absolute flex items-center justify-center"
          style={{ left: `${s.x}%`, top: `${s.y}%`, width: `${s.w}%`, height: `${s.h}%`, zIndex: s.z, animationDelay: `${i * 0.08}s` }}
        >
          <img
            src={it.cutout_url}
            alt={it.name}
            className="max-h-full max-w-full drop-shadow-[0_18px_22px_rgba(0,0,0,.3)]"
            style={{ transform: `rotate(${s.r}deg)` }}
          />
        </div>
      ))}
    </div>
  )
}

export default function Today() {
  const user = useUser()
  const navigate = useNavigate()
  const [occasion, setOccasion] = useState<Occasion>('casual')
  const [weather, setWeather] = useState<{ tempC: number; rain: boolean } | null>(null)
  const [outfits, setOutfits] = useState<Outfit[] | null>(null)
  const [count, setCount] = useState<number | null>(null)
  const [k, setK] = useState(0)
  const [why, setWhy] = useState(false)
  const [worn, setWorn] = useState<Record<number, boolean>>({})
  const [toast, setToast] = useState<string | null>(null)

  useEffect(() => {
    currentWeather().then(setWeather)
    api.items(user.id).then((xs) => setCount(xs.length))
  }, [user.id])

  useEffect(() => {
    setOutfits(null)
    setK(0)
    setWorn({})
    api
      .outfits(user.id, occasion, weather?.tempC ?? null, weather?.rain ?? false, 3)
      .then(setOutfits)
      .catch(() => setOutfits([]))
  }, [user.id, occasion, weather])

  useEffect(() => {
    if (!toast) return
    const t = setTimeout(() => setToast(null), 2200)
    return () => clearTimeout(t)
  }, [toast])

  const look = outfits?.[k]
  const lead = look?.items.find((i) => i.category === 'top' || i.category === 'dress') ?? look?.items[0]
  const field = fieldFrom(lead?.color_rgb)
  const ink = inkOn(field)
  const accent = look?.items.find((i) => i !== lead)?.color_rgb

  async function feedback(kind: 'like' | 'dislike' | 'wear') {
    if (!look) return
    await api.event(user.id, kind, look.items.map((i) => i.id), { occasion })
    if (kind === 'wear') setWorn((w) => ({ ...w, [k]: true }))
    if (kind === 'dislike') {
      setToast('✕')
      setK((v) => (outfits && v + 1 < outfits.length ? v + 1 : v))
    }
    if (kind === 'like') setToast('♥')
  }

  const empty = outfits && outfits.length === 0

  return (
    <div className="relative min-h-full overflow-hidden transition-colors duration-700" style={{ background: rgbCss(field), color: ink }}>
      {toast && <Toast>{toast}</Toast>}
      <svg aria-hidden className="pointer-events-none absolute inset-0 h-full w-full" preserveAspectRatio="none" viewBox="0 0 390 844">
        <circle cx={k === 1 ? 80 : 300} cy="150" r="190" fill={rgbCss(accent, 0.55)} className="transition-all duration-700" />
        <path d="M0 610C120 550 260 670 390 590" stroke={ink} strokeOpacity="0.25" fill="none" />
      </svg>

      <div className="relative mx-auto flex min-h-full max-w-[520px] flex-col px-5 pb-32 pt-6">
        <header className="flex items-center justify-between">
          <div className="flex items-center gap-2 text-lg">
            {weather?.rain ? <Icon.Rain /> : <Icon.Sun />}
            {weather ? `${weather.tempC}°` : ''}
          </div>
          <div className="no-scrollbar flex gap-1 overflow-x-auto">
            {OCCASIONS.map(([o, label]) => (
              <button
                key={o}
                onClick={() => setOccasion(o)}
                className="h-10 shrink-0 rounded-full px-3.5 text-sm transition"
                style={occasion === o ? { background: ink, color: rgbCss(field) } : { opacity: 0.65 }}
              >
                {label}
              </button>
            ))}
          </div>
        </header>

        <div className="relative mt-6 flex-1">
          {!outfits && <Pulse color={ink} />}
          {empty && (
            <Link to="/closet" className="mt-24 flex flex-col items-center gap-4">
              <span className="orb-solid" style={{ background: ink, color: rgbCss(field) }}>
                <Icon.Plus size={30} />
              </span>
              <span className="serif text-3xl italic">{count ? `${count} / 3+` : 'add pieces'}</span>
            </Link>
          )}
          {look && <Collage key={`${occasion}-${k}`} items={look.items} />}
          {worn[k] && (
            <div className="rise absolute right-2 top-2 grid h-24 w-24 -rotate-12 place-items-center rounded-full border-2 text-2xl italic serif" style={{ borderColor: ink }}>
              worn
            </div>
          )}
          {look && why && (
            <ul className="rise absolute inset-x-0 bottom-0 flex flex-wrap justify-center gap-2" aria-label="推荐理由">
              {look.reasons.map((r) => (
                <li key={r} className="rounded-full px-3 py-1 text-xs" style={{ background: ink, color: rgbCss(field) }}>
                  {r}
                </li>
              ))}
            </ul>
          )}
        </div>

        {look && (
          <>
            <div className="mt-4 flex items-center justify-center gap-2">
              {outfits!.map((_, j) => (
                <button
                  key={j}
                  onClick={() => setK(j)}
                  aria-label={`第 ${j + 1} 套`}
                  className="h-2 rounded-full transition-all duration-500"
                  style={{ width: j === k ? 28 : 8, background: ink, opacity: j === k ? 1 : 0.35 }}
                />
              ))}
              <button onClick={() => setWhy((v) => !v)} aria-label="为什么推荐这套" className="ml-3 opacity-70 hover:opacity-100">
                <Icon.Sparkle size={18} />
              </button>
            </div>
            <div className="mt-6 flex items-center justify-between">
              <button onClick={() => feedback('dislike')} aria-label="不喜欢这套" className="orb">
                <Icon.X />
              </button>
              <button onClick={() => feedback('like')} aria-label="喜欢这套" className="orb">
                <Icon.Heart size={22} />
              </button>
              <button
                onClick={() => navigate('/try-on', { state: { itemIds: look.items.map((i) => i.id) } })}
                aria-label="试穿这套"
                className="orb-solid"
                style={{ background: ink, color: rgbCss(field) }}
              >
                <Icon.Hanger />
              </button>
              <button onClick={() => feedback('wear')} aria-label="今天穿这套" className="orb" disabled={!!worn[k]}>
                <Icon.Check />
              </button>
              <button onClick={() => setK((v) => (v + 1) % outfits!.length)} aria-label="下一套" className="orb">
                <Icon.Right />
              </button>
            </div>
          </>
        )}
      </div>
    </div>
  )
}
