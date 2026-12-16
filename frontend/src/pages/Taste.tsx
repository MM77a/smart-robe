import { useEffect, useRef, useState, type PointerEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { api, type DeckCard, type Inspiration, type InspirationSource } from '../api'
import { Icon, STYLE_COLOR, Toast, fieldFrom, inkOn, rgbCss } from '../lib/look'
import { useUser } from '../session'

const RING_R = 26
const RING_C = 2 * Math.PI * RING_R
const READY_AT = 5

/** The ring fills with one colour per liked image (its most likely style). */
function TasteRing({ liked }: { liked: Inspiration[] }) {
  const counts = new Map<string, number>()
  for (const x of liked) {
    const k = x.top_styles[0]?.style
    if (k) counts.set(k, (counts.get(k) ?? 0) + 1)
  }
  let start = 0
  const segs = [...counts.entries()].map(([k, n]) => {
    const f = n / Math.max(liked.length, 1)
    const seg = { k, dash: `${Math.max(f * RING_C - 2, 0)} ${RING_C}`, offset: -start * RING_C }
    start += f
    return seg
  })
  return (
    <svg width="64" height="64" viewBox="0 0 64 64" role="img" aria-label={`已喜欢 ${liked.length} 张`}>
      <circle cx="32" cy="32" r={RING_R} fill="none" stroke="currentColor" strokeOpacity="0.15" strokeWidth="6" />
      {segs.map((s) => (
        <circle
          key={s.k}
          cx="32"
          cy="32"
          r={RING_R}
          fill="none"
          stroke={STYLE_COLOR[s.k] ?? '#C9B79C'}
          strokeWidth="6"
          strokeDasharray={s.dash}
          strokeDashoffset={s.offset}
          transform="rotate(-90 32 32)"
          className="transition-all duration-500"
        />
      ))}
      <text x="32" y="38" textAnchor="middle" className="serif" fontSize="20" fill="currentColor">
        {liked.length}
      </text>
    </svg>
  )
}

export default function Taste() {
  const user = useUser()
  const navigate = useNavigate()
  const [deck, setDeck] = useState<DeckCard[]>([])
  const [i, setI] = useState(0)
  const [liked, setLiked] = useState<Inspiration[]>([])
  const [drag, setDrag] = useState(0)
  const [fly, setFly] = useState<0 | 1 | -1>(0)
  const [sheet, setSheet] = useState(false)
  const [toast, setToast] = useState<string | null>(null)
  const start = useRef<number | null>(null)
  const fileRef = useRef<HTMLInputElement>(null)
  const source = useRef<InspirationSource>('liked')

  useEffect(() => {
    api.deck().then(setDeck)
    api.inspirations(user.id).then((xs) => setLiked(xs.filter((x) => x.source === 'liked' || x.source === 'saved')))
  }, [user.id])

  useEffect(() => {
    if (!toast) return
    const t = setTimeout(() => setToast(null), 2600)
    return () => clearTimeout(t)
  }, [toast])

  const card = deck.length ? deck[i % deck.length] : null
  const next = deck.length ? deck[(i + 1) % deck.length] : null
  const field = fieldFrom(card?.color_rgb)
  const ink = inkOn(field)

  function decide(like: boolean) {
    if (!card || fly) return
    setFly(like ? 1 : -1)
    if (like) {
      api
        .likeCard(user.id, card.id)
        .then((x) => setLiked((l) => [...l, x]))
        .catch((e: Error) => setToast(e.message))
    }
    setTimeout(() => {
      setI((v) => v + 1)
      setFly(0)
      setDrag(0)
    }, 320)
  }

  async function undo() {
    const last = liked[liked.length - 1]
    if (!last) return
    setLiked((l) => l.slice(0, -1))
    setI((v) => Math.max(0, v - 1))
    await api.deleteInspiration(last.id).catch(() => undefined)
  }

  function onDown(e: PointerEvent) {
    start.current = e.clientX
    ;(e.target as Element).setPointerCapture?.(e.pointerId)
  }
  function onMove(e: PointerEvent) {
    if (start.current != null) setDrag(e.clientX - start.current)
  }
  function onUp() {
    if (start.current == null) return
    start.current = null
    if (Math.abs(drag) > 110) decide(drag > 0)
    else setDrag(0)
  }

  async function upload(files: FileList | null) {
    if (!files?.length) return
    setSheet(false)
    setToast(`0 / ${files.length}`)
    let done = 0
    for (const f of Array.from(files)) {
      try {
        const x = await api.addInspiration(user.id, f, source.current)
        if (x.source === 'liked' || x.source === 'saved') setLiked((l) => [...l, x])
      } catch (e) {
        setToast((e as Error).message)
      }
      done += 1
      setToast(`${done} / ${files.length}`)
    }
  }

  const transform = fly
    ? `translateX(${fly * 130}%) rotate(${fly * 22}deg)`
    : `translateX(${drag}px) rotate(${drag / 18}deg)`
  const tilt = Math.max(-1, Math.min(1, drag / 140))

  return (
    <div className="relative h-full overflow-hidden transition-colors duration-700" style={{ background: rgbCss(field), color: ink }}>
      {toast && <Toast>{toast}</Toast>}
      <div aria-hidden className="pointer-events-none absolute inset-0 bg-ink/30" />
      <div
        aria-hidden
        className="drift pointer-events-none absolute -right-1/3 -top-1/4 aspect-square w-[110%] rounded-full opacity-30"
        style={{ background: `radial-gradient(circle, ${rgbCss(card?.color_rgb)} 0%, transparent 65%)` }}
      />
      <div className="relative mx-auto flex h-full max-w-[520px] flex-col px-5 pb-8 pt-6">
        <header className="flex items-center justify-between">
          <TasteRing liked={liked} />
          <button onClick={() => setSheet(true)} aria-label="上传自己的图片" className="orb">
            <Icon.Plus />
          </button>
        </header>

        <div className="relative my-6 flex-1">
          {next && (
            <div
              className="absolute inset-0 scale-[0.94] rounded-[32px] opacity-60 transition-all duration-500"
              style={{ background: rgbCss(fieldFrom(next.color_rgb)), transform: 'rotate(-4deg) translateY(14px) scale(0.94)' }}
            />
          )}
          {card && (
            <div
              onPointerDown={onDown}
              onPointerMove={onMove}
              onPointerUp={onUp}
              onPointerCancel={onUp}
              className="absolute inset-0 flex touch-none select-none items-center justify-center overflow-hidden rounded-[32px] shadow-2xl"
              style={{
                background: rgbCss(fieldFrom(card.color_rgb)),
                transform,
                transition: start.current != null ? 'none' : 'transform .45s cubic-bezier(.2,.8,.2,1)',
              }}
            >
              <svg className="absolute inset-0 h-full w-full" viewBox="0 0 340 520" preserveAspectRatio="none" aria-hidden>
                <circle cx="270" cy="96" r="120" fill="#fff" fillOpacity="0.1" />
                <path d="M-20 420C80 360 200 470 362 380" stroke={ink} strokeOpacity="0.3" fill="none" />
              </svg>
              <img
                src={card.image_url}
                alt=""
                draggable={false}
                className="relative max-h-[72%] max-w-[78%] drop-shadow-[0_24px_30px_rgba(0,0,0,.35)]"
              />
              <span
                className="absolute left-6 top-6 rounded-full border-2 px-4 py-1 text-sm transition-opacity"
                style={{ opacity: tilt > 0.2 ? tilt : 0, borderColor: ink }}
              >
                <Icon.Heart size={18} />
              </span>
              <span
                className="absolute right-6 top-6 rounded-full border-2 px-4 py-1 text-sm transition-opacity"
                style={{ opacity: tilt < -0.2 ? -tilt : 0, borderColor: ink }}
              >
                <Icon.X size={18} />
              </span>
            </div>
          )}
        </div>

        <div className="flex items-center justify-center gap-8">
          <button onClick={() => decide(false)} aria-label="跳过" className="orb">
            <Icon.X />
          </button>
          <button
            onClick={() => decide(true)}
            aria-label="喜欢"
            className="orb-solid shadow-2xl"
            style={{ background: ink, color: rgbCss(field) }}
          >
            <Icon.Heart size={30} />
          </button>
          {liked.length >= READY_AT ? (
            <button onClick={() => navigate('/dna')} aria-label="查看我的风格" className="orb-solid !h-14 !w-14" style={{ background: ink, color: rgbCss(field) }}>
              <Icon.Right />
            </button>
          ) : (
            <button onClick={undo} aria-label="撤回" className="orb" disabled={!liked.length}>
              <Icon.Undo />
            </button>
          )}
        </div>
      </div>

      {sheet && (
        <div className="fixed inset-0 z-40 flex items-end bg-ink/60 backdrop-blur-sm" onClick={() => setSheet(false)}>
          <div className="rise mx-auto mb-6 flex w-[min(92vw,480px)] justify-around rounded-[28px] bg-bone p-6 text-ink" onClick={(e) => e.stopPropagation()}>
            {(
              [
                ['liked', '喜欢的', <Icon.Heart key="h" size={26} />],
                ['saved', '收藏的', <Icon.Bookmark key="b" size={26} />],
                ['purchased', '买过的', <Icon.Bag key="g" size={26} />],
                ['worn', '穿过的', <Icon.Camera key="c" size={26} />],
              ] as const
            ).map(([src, label, icon]) => (
              <button
                key={src}
                onClick={() => {
                  source.current = src
                  fileRef.current?.click()
                }}
                className="flex flex-col items-center gap-2 text-xs"
              >
                <span className="grid h-16 w-16 place-items-center rounded-full bg-ink text-bone">{icon}</span>
                {label}
              </button>
            ))}
          </div>
        </div>
      )}
      <input ref={fileRef} type="file" accept="image/*" multiple hidden onChange={(e) => upload(e.target.files)} />
    </div>
  )
}
