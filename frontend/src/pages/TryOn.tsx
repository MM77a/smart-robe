import { useEffect, useRef, useState } from 'react'
import { useLocation } from 'react-router-dom'
import { api, type Item, type Provider, type TryOnJob } from '../api'
import { Icon, Pulse, Toast, rgbCss } from '../lib/look'
import { useSession, useUser } from '../session'

// The last photo survives moving between tabs (not page reloads: it never leaves the browser until a try-on).
let lastPhoto: File | null = null

const MODES: { id: Provider; label: string }[] = [
  { id: 'overlay', label: '秒出' },
  { id: 'diffusion_fast', label: '逼真' },
]

export default function TryOn() {
  const user = useUser()
  const { health } = useSession()
  const location = useLocation()
  const preset = (location.state as { itemIds?: string[] } | null)?.itemIds
  const [items, setItems] = useState<Item[]>([])
  const [selected, setSelected] = useState<string[]>(preset ?? [])
  const [photo, setPhoto] = useState<File | null>(lastPhoto)
  const [preview, setPreview] = useState<string | null>(null)
  const [mode, setMode] = useState<Provider>(health?.tryon === 'diffusion_fast' ? 'diffusion_fast' : 'overlay')
  const [job, setJob] = useState<TryOnJob | null>(null)
  const [pos, setPos] = useState(50)
  const [toast, setToast] = useState<string | null>(null)
  const fileRef = useRef<HTMLInputElement>(null)

  useEffect(() => {
    api.items(user.id).then(setItems)
  }, [user.id])

  useEffect(() => {
    lastPhoto = photo
    if (!photo) return
    const url = URL.createObjectURL(photo)
    setPreview(url)
    setJob(null)
    return () => URL.revokeObjectURL(url)
  }, [photo])

  useEffect(() => {
    if (!job || job.status === 'done' || job.status === 'failed') return
    const t = setTimeout(() => api.tryOnStatus(job.id).then(setJob).catch((e: Error) => setToast(e.message)), 1000)
    return () => clearTimeout(t)
  }, [job])

  useEffect(() => {
    if (job?.status === 'failed') setToast(job.error ?? 'failed')
    if (job?.status === 'done') setPos(15)
  }, [job?.status, job?.error])

  useEffect(() => {
    if (!toast) return
    const t = setTimeout(() => setToast(null), 3500)
    return () => clearTimeout(t)
  }, [toast])

  function toggle(id: string) {
    setSelected((s) => (s.includes(id) ? s.filter((x) => x !== id) : [...s, id]))
  }

  async function start() {
    if (!photo || !selected.length) return
    try {
      setJob(await api.startTryOn(user.id, photo, selected, mode))
    } catch (e) {
      setToast((e as Error).message)
    }
  }

  const busy = job != null && (job.status === 'queued' || job.status === 'running')
  const result = job?.status === 'done' ? job.result_url : null

  return (
    <div className="relative h-full overflow-hidden bg-ink">
      {toast && <Toast>{toast}</Toast>}

      {preview ? (
        <div className="absolute inset-0">
          <img src={preview} alt="你的照片" className="absolute inset-0 h-full w-full object-cover" />
          {result && (
            <>
              <img
                src={result}
                alt="试穿效果"
                className="absolute inset-0 h-full w-full object-cover"
                style={{ clipPath: `inset(0 0 0 ${pos}%)` }}
              />
              <div className="absolute inset-y-0 w-px bg-bone" style={{ left: `${pos}%` }} />
              <input
                type="range"
                min={0}
                max={100}
                value={pos}
                onChange={(e) => setPos(Number(e.target.value))}
                aria-label="拖动对比试穿前后"
                className="scrub absolute inset-x-0 top-1/2 h-12 w-full -translate-y-1/2"
              />
            </>
          )}
          {busy && (
            <div className="absolute inset-0 grid place-items-center bg-ink/40 backdrop-blur-[2px]">
              <Pulse color="#F3EEE6" />
            </div>
          )}
          <div aria-hidden className="pointer-events-none absolute inset-0 bg-gradient-to-b from-ink/60 via-transparent to-ink/90" />
        </div>
      ) : (
        <button
          onClick={() => fileRef.current?.click()}
          className="absolute inset-0 flex flex-col items-center justify-center gap-6"
          aria-label="上传一张全身照"
        >
          <svg aria-hidden viewBox="0 0 120 220" className="h-[46vh] text-bone/25" fill="none" stroke="currentColor" strokeWidth="1.2">
            <circle cx="60" cy="26" r="16" />
            <path d="M30 60c8-10 52-10 60 0l10 70H20zM38 130l-6 84M82 130l6 84M60 130v84" />
          </svg>
          <span className="orb-solid bg-bone text-ink">
            <Icon.Camera size={30} />
          </span>
        </button>
      )}

      <div className="relative mx-auto flex h-full max-w-[520px] flex-col px-5 pb-28 pt-6">
        <header className="flex items-center justify-between">
          <div className="flex rounded-full bg-ink/50 p-1 backdrop-blur">
            {MODES.map((m) => (
              <button
                key={m.id}
                onClick={() => setMode(m.id)}
                className={`h-10 rounded-full px-4 text-sm transition ${mode === m.id ? 'bg-bone text-ink' : 'text-bone/70'}`}
              >
                {m.label}
              </button>
            ))}
          </div>
          {preview && (
            <button onClick={() => fileRef.current?.click()} aria-label="换一张照片" className="orb bg-ink/40 backdrop-blur">
              <Icon.Camera />
            </button>
          )}
        </header>
        {result && (
          <div className="serif mt-4 flex justify-between text-xl italic">
            <span style={{ opacity: pos > 50 ? 1 : 0.5 }}>before</span>
            <span style={{ opacity: pos <= 50 ? 1 : 0.5 }}>after</span>
          </div>
        )}

        <div className="mt-auto">
          <div className="no-scrollbar -mx-5 flex gap-3 overflow-x-auto px-5 pb-4">
            {items.map((it) => {
              const on = selected.includes(it.id)
              return (
                <button
                  key={it.id}
                  onClick={() => toggle(it.id)}
                  aria-pressed={on}
                  aria-label={it.name}
                  className="grid h-24 w-20 shrink-0 place-items-center rounded-2xl p-2 transition"
                  style={{ background: rgbCss(it.color_rgb, on ? 0.95 : 0.35), outline: on ? '2px solid #F3EEE6' : 'none', outlineOffset: 2 }}
                >
                  <img src={it.cutout_url} alt="" className="max-h-full max-w-full" />
                </button>
              )
            })}
          </div>
          <div className="flex justify-center">
            <button
              onClick={start}
              disabled={!photo || !selected.length || busy}
              aria-label="开始试穿"
              className="orb-solid bg-bone text-ink shadow-2xl"
            >
              <Icon.Hanger />
            </button>
          </div>
        </div>
      </div>
      <input ref={fileRef} type="file" accept="image/*" hidden onChange={(e) => setPhoto(e.target.files?.[0] ?? null)} />
    </div>
  )
}
