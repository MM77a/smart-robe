import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { api, type Category, type Insights, type Inspiration, type Item, type StyleDna } from '../api'
import { Icon, Pulse, STYLE_COLOR, Toast, fieldFrom, inkOn, rgbCss } from '../lib/look'
import { useUser } from '../session'

const CATS: [Category, string][] = [
  ['top', '上衣'],
  ['bottom', '下装'],
  ['dress', '连衣裙'],
  ['outerwear', '外套'],
  ['shoes', '鞋'],
]

type Tile = { id: string; src: string; rgb: number[] | null; color: string; badge?: number | string; item?: Item; insp?: Inspiration }

export default function Closet() {
  const user = useUser()
  const [mode, setMode] = useState<'owned' | 'wanted'>('owned')
  const [items, setItems] = useState<Item[] | null>(null)
  const [insp, setInsp] = useState<Inspiration[]>([])
  const [dna, setDna] = useState<StyleDna | null>(null)
  const [stats, setStats] = useState<Insights | null>(null)
  const [color, setColor] = useState<string | null>(null)
  const [open, setOpen] = useState<Tile | null>(null)
  const [toast, setToast] = useState<string | null>(null)
  const fileRef = useRef<HTMLInputElement>(null)

  const load = useCallback(() => {
    api.items(user.id).then(setItems)
    api.inspirations(user.id).then(setInsp)
    api.styleDna(user.id).then(setDna)
    api.insights(user.id).then(setStats)
  }, [user.id])
  useEffect(load, [load])

  useEffect(() => {
    if (!toast) return
    const t = setTimeout(() => setToast(null), 2600)
    return () => clearTimeout(t)
  }, [toast])

  const tiles: Tile[] = useMemo(() => {
    if (mode === 'owned')
      return (items ?? []).map((it) => ({ id: it.id, src: it.cutout_url, rgb: it.color_rgb, color: it.color, badge: it.wear_count, item: it }))
    return insp
      .filter((x) => x.source === 'liked' || x.source === 'saved')
      .map((x) => ({ id: x.id, src: x.image_url, rgb: null, color: x.color, insp: x }))
  }, [mode, items, insp])

  // one swatch per colour name present, using the first garment's measured colour
  const swatches = useMemo(() => {
    const m = new Map<string, number[] | null>()
    for (const t of tiles) if (!m.has(t.color) && t.color !== 'unknown') m.set(t.color, t.rgb)
    return [...m.entries()].slice(0, 8)
  }, [tiles])

  async function upload(files: FileList | null) {
    if (!files?.length) return
    let done = 0
    setToast(`0 / ${files.length}`)
    for (const f of Array.from(files)) {
      try {
        if (mode === 'owned') await api.uploadItem(user.id, f)
        else await api.addInspiration(user.id, f, 'liked')
      } catch (e) {
        setToast((e as Error).message)
      }
      done += 1
      setToast(`${done} / ${files.length}`)
    }
    load()
  }

  async function remove(t: Tile) {
    setOpen(null)
    if (t.item) await api.deleteItem(t.item.id)
    if (t.insp) await api.deleteInspiration(t.insp.id)
    load()
  }

  async function recategorize(it: Item, category: Category) {
    const updated = await api.updateItem(it.id, { category })
    setItems((xs) => xs?.map((x) => (x.id === it.id ? updated : x)) ?? null)
    setOpen((o) => (o ? { ...o, item: updated } : o))
  }

  const mix = dna?.[mode].styles.slice(0, 7) ?? []
  const count = mode === 'owned' ? (items?.length ?? 0) : tiles.length

  return (
    <div className="min-h-full bg-bone text-ink">
      {toast && <Toast>{toast}</Toast>}
      <div className="mx-auto max-w-[720px] px-5 pb-32 pt-6">
        <header className="flex items-center justify-between">
          <div className="flex rounded-full bg-sand p-1">
            {(
              [
                ['owned', '已有'],
                ['wanted', '想要'],
              ] as const
            ).map(([k, label]) => (
              <button
                key={k}
                onClick={() => {
                  setMode(k)
                  setColor(null)
                }}
                className={`h-10 rounded-full px-4 text-sm transition ${mode === k ? 'bg-ink text-bone' : ''}`}
              >
                {label}
              </button>
            ))}
          </div>
          <div className="flex items-center gap-3">
            <span className="serif text-4xl">{count}</span>
            <button onClick={() => fileRef.current?.click()} aria-label="添加图片" className="orb-solid !h-12 !w-12 bg-ink text-bone">
              <Icon.Plus />
            </button>
          </div>
        </header>

        {mix.length > 0 && (
          <div className="mt-5 flex h-14 overflow-hidden rounded-2xl" role="img" aria-label="风格构成">
            {mix.map((s) => (
              <span
                key={s.style}
                title={`${s.label_zh} ${Math.round(s.share * 100)}%`}
                className="transition-[flex-grow] duration-700 ease-out"
                style={{ flexGrow: s.share, flexBasis: 0, background: STYLE_COLOR[s.style] }}
              />
            ))}
          </div>
        )}

        {mode === 'owned' && stats && stats.total_items > 0 && (
          <div className="mt-4 grid grid-cols-3 gap-3 text-center">
            {(
              [
                [`${Math.round(stats.utilization * 100)}%`, '30 天穿过'],
                [String(stats.possible_outfits), '可搭配'],
                [stats.avg_cost_per_wear != null ? `¥${stats.avg_cost_per_wear.toFixed(0)}` : '—', '每次成本'],
              ] as const
            ).map(([v, l]) => (
              <div key={l} className="rounded-2xl bg-sand/60 py-3">
                <div className="serif text-3xl leading-none">{v}</div>
                <div className="mt-1 text-[11px] text-ink/60">{l}</div>
              </div>
            ))}
          </div>
        )}

        {swatches.length > 1 && (
          <div className="mt-5 flex flex-wrap gap-2.5">
            {swatches.map(([name, rgb]) => (
              <button
                key={name}
                onClick={() => setColor(color === name ? null : name)}
                aria-label={`只看 ${name}`}
                aria-pressed={color === name}
                className="h-8 w-8 rounded-full ring-1 ring-ink/10 transition"
                style={{ background: rgbCss(rgb), outline: color === name ? '2px solid #0E0D0C' : 'none', outlineOffset: 2 }}
              />
            ))}
          </div>
        )}

        {items == null ? (
          <Pulse />
        ) : tiles.length === 0 ? (
          <button onClick={() => fileRef.current?.click()} className="mt-20 flex w-full flex-col items-center gap-4" aria-label="添加图片">
            <span className="orb-solid bg-ink text-bone">
              <Icon.Plus size={30} />
            </span>
          </button>
        ) : (
          <div className="mt-5 grid grid-cols-3 gap-2.5 sm:grid-cols-4">
            {tiles.map((t, i) => {
              const bg = t.rgb ? fieldFrom(t.rgb) : null
              const dim = color != null && t.color !== color
              return (
                <button
                  key={t.id}
                  onClick={() => setOpen(t)}
                  className="rise relative grid aspect-[4/5] place-items-center overflow-hidden rounded-[20px] transition duration-500 hover:scale-[1.03]"
                  style={{ background: bg ? rgbCss(bg) : '#E3DCD0', opacity: dim ? 0.15 : 1, animationDelay: `${Math.min(i, 12) * 0.03}s` }}
                  aria-label={t.item?.name ?? '灵感图'}
                >
                  <img src={t.src} alt="" loading="lazy" className={t.item || t.src.endsWith('.png') ? 'max-h-[85%] max-w-[85%]' : 'h-full w-full object-cover'} />
                  {t.badge != null && (
                    <span className="serif absolute bottom-1.5 right-2.5 text-lg" style={{ color: inkOn(bg) }}>
                      {t.badge}
                    </span>
                  )}
                </button>
              )
            })}
          </div>
        )}
      </div>

      {open && (
        <div className="fixed inset-0 z-40 flex items-end justify-center bg-ink/70 backdrop-blur-sm" onClick={() => setOpen(null)}>
          <div
            className="rise mb-4 w-[min(94vw,520px)] overflow-hidden rounded-[32px]"
            style={{ background: open.rgb ? rgbCss(fieldFrom(open.rgb)) : '#E3DCD0', color: inkOn(open.rgb ? fieldFrom(open.rgb) : null) }}
            onClick={(e) => e.stopPropagation()}
          >
            <div className="grid h-[46vh] place-items-center p-6">
              <img src={open.item ? open.item.image_url : open.src} alt="" className="max-h-full max-w-full rounded-2xl object-contain" />
            </div>
            <div className="flex flex-wrap items-center gap-2 px-5 pb-5">
              {open.item &&
                CATS.map(([c, label]) => (
                  <button
                    key={c}
                    onClick={() => recategorize(open.item!, c)}
                    className="h-10 rounded-full px-3.5 text-sm"
                    style={open.item!.category === c ? { background: 'currentColor' } : { border: '1px solid currentColor', opacity: 0.7 }}
                  >
                    <span style={open.item!.category === c ? { color: rgbCss(fieldFrom(open.rgb)) } : undefined}>{label}</span>
                  </button>
                ))}
              {open.insp && (
                <div className="flex gap-2">
                  {open.insp.top_styles.map((s) => (
                    <span key={s.style} className="flex items-center gap-1.5 text-sm">
                      <span className="h-3 w-3 rounded-full" style={{ background: STYLE_COLOR[s.style] }} />
                      {s.label_zh}
                    </span>
                  ))}
                </div>
              )}
              <button onClick={() => remove(open)} aria-label="删除" className="orb ml-auto !h-11 !w-11">
                <Icon.Trash />
              </button>
            </div>
          </div>
        </div>
      )}
      <input ref={fileRef} type="file" accept="image/*" multiple hidden onChange={(e) => upload(e.target.files)} />
    </div>
  )
}
