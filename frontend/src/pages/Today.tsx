import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api, currentWeather, type EventKind, type Occasion, type Outfit } from '../api'
import { CATEGORY_LABEL, Empty, ErrorNote, ItemImage, PageTitle, Spinner } from '../components/ui'
import { useSession, useUser } from '../session'

const ORDER = ['outerwear', 'top', 'dress', 'bottom', 'shoes']

export default function Today() {
  const user = useUser()
  const { meta } = useSession()
  const [occasion, setOccasion] = useState<Occasion>(user.quiz?.occasions[0] ?? 'casual')
  const [temp, setTemp] = useState<number | null>(null)
  const [rain, setRain] = useState(false)
  const [weatherSource, setWeatherSource] = useState<'locating' | 'live' | 'manual'>('locating')
  const [outfits, setOutfits] = useState<Outfit[] | null>(null)
  const [itemCount, setItemCount] = useState<number | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [feedback, setFeedback] = useState<Record<number, EventKind>>({})

  useEffect(() => {
    currentWeather().then((w) => {
      if (w) {
        setTemp(w.tempC)
        setRain(w.rain)
        setWeatherSource('live')
      } else {
        setTemp(18)
        setWeatherSource('manual')
      }
    })
    api.items(user.id).then((items) => setItemCount(items.length))
  }, [user.id])

  const load = useCallback(() => {
    if (weatherSource === 'locating') return
    setOutfits(null)
    setError(null)
    setFeedback({})
    api
      .outfits(user.id, occasion, temp, rain, 3)
      .then(setOutfits)
      .catch((e: Error) => setError(e.message))
  }, [user.id, occasion, temp, rain, weatherSource])

  useEffect(load, [load])

  async function react(i: number, kind: EventKind) {
    const o = outfits![i]
    await api.event(user.id, kind, o.items.map((x) => x.id), { occasion, temp_c: temp })
    setFeedback((f) => ({ ...f, [i]: kind }))
  }

  const today = new Date().toLocaleDateString(undefined, { weekday: 'long', month: 'long', day: 'numeric' })

  return (
    <div>
      <PageTitle kicker={today} title={`Good to see you, ${user.name}.`}>
        {user.archetype && (
          <>
            Style profile: <b className="text-ink">{user.archetype}</b>.{' '}
          </>
        )}
        Three looks from your own wardrobe, chosen for the weather and your plans.
      </PageTitle>

      <div className="card mb-8 flex flex-wrap items-center gap-x-8 gap-y-4 px-5 py-4">
        <div>
          <p className="label mb-2">Plans</p>
          <div className="flex flex-wrap gap-2">
            {meta &&
              (Object.keys(meta.occasions) as Occasion[]).map((o) => (
                <button key={o} className={o === occasion ? 'chip-on' : 'chip'} onClick={() => setOccasion(o)}>
                  <span className="capitalize">{o}</span>
                </button>
              ))}
          </div>
        </div>
        <div className="min-w-56 flex-1">
          <p className="label mb-2">
            Weather {weatherSource === 'live' ? '· your location now' : weatherSource === 'manual' ? '· set manually' : ''}
          </p>
          {temp == null ? (
            <Spinner label="Checking the weather…" />
          ) : (
            <div className="flex items-center gap-4">
              <input
                type="range"
                min={-10}
                max={38}
                value={temp}
                onChange={(e) => {
                  setTemp(Number(e.target.value))
                  setWeatherSource('manual')
                }}
                className="flex-1 accent-forest"
              />
              <span className="w-14 text-right font-display text-2xl">{temp}°</span>
              <label className="flex items-center gap-2 text-sm">
                <input type="checkbox" checked={rain} onChange={(e) => setRain(e.target.checked)} className="accent-forest" />
                Rain
              </label>
            </div>
          )}
        </div>
      </div>

      {error && <ErrorNote>{error}</ErrorNote>}
      {!error && outfits == null && <Spinner label="Styling…" />}
      {outfits && outfits.length === 0 && (
        <Empty title={itemCount === 0 ? 'Your wardrobe is empty' : 'No complete outfit fits these conditions'}>
          {itemCount === 0 ? (
            <>
              Add a few photos of your clothes (at least a top and a bottom, or a dress) in{' '}
              <Link className="underline" to="/wardrobe">Wardrobe</Link>.
            </>
          ) : (
            <>Try another occasion or temperature, or add pieces that cover it in your <Link className="underline" to="/wardrobe">Wardrobe</Link>.</>
          )}
        </Empty>
      )}
      {outfits && outfits.length > 0 && (
        <div className="grid gap-6 lg:grid-cols-3">
          {outfits.map((o, i) => (
            <OutfitCard key={o.items.map((x) => x.id).join()} outfit={o} rank={i} done={feedback[i]} onReact={(k) => react(i, k)} />
          ))}
        </div>
      )}
    </div>
  )
}

function OutfitCard({
  outfit,
  rank,
  done,
  onReact,
}: {
  outfit: Outfit
  rank: number
  done?: EventKind
  onReact: (k: EventKind) => void
}) {
  const nav = useNavigate()
  const items = [...outfit.items].sort((a, b) => ORDER.indexOf(a.category) - ORDER.indexOf(b.category))
  const [hero, ...rest] = items
  return (
    <article className={`card flex flex-col overflow-hidden ${done === 'dislike' ? 'opacity-50' : ''}`}>
      <div className="grid grid-cols-2 gap-px bg-line">
        <ItemImage item={hero} className="col-span-2 h-56 bg-card" />
        {rest.map((it, i) => (
          <ItemImage
            key={it.id}
            item={it}
            className={`h-32 ${rest.length % 2 === 1 && i === rest.length - 1 ? 'col-span-2' : ''}`}
          />
        ))}
      </div>
      <div className="flex flex-1 flex-col gap-3 p-5">
        <div className="flex items-baseline justify-between">
          <h3 className="font-display text-xl">Look {rank + 1}</h3>
          <span className="text-sm text-muted" title="Overall match score">
            {Math.round(outfit.score * 100)}% match
          </span>
        </div>
        <ul className="text-sm text-muted">
          {items.map((it) => (
            <li key={it.id}>
              <span className="text-ink">{it.name || it.color}</span> · {CATEGORY_LABEL[it.category]}
            </li>
          ))}
        </ul>
        <ul className="space-y-1 text-sm">
          {outfit.reasons.map((r) => (
            <li key={r} className="flex gap-2">
              <span className="text-sage">✦</span>
              {r}
            </li>
          ))}
        </ul>
        <div className="mt-auto flex flex-wrap gap-2 pt-3">
          {done ? (
            <p className="text-sm text-muted">
              {done === 'wear' ? 'Logged as worn today. Enjoy!' : done === 'like' ? 'Saved. I will suggest more like this.' : 'Got it, not this one.'}
            </p>
          ) : (
            <>
              <button className="btn-primary" onClick={() => onReact('wear')}>Wear today</button>
              <button className="btn-ghost" onClick={() => onReact('like')} title="More like this">♥</button>
              <button className="btn-ghost" onClick={() => onReact('dislike')} title="Not for me">✕</button>
            </>
          )}
          <button className="btn-ghost ml-auto" onClick={() => nav('/try-on', { state: { itemIds: outfit.items.map((x) => x.id) } })}>
            Try on
          </button>
        </div>
      </div>
    </article>
  )
}
