import { useEffect, useRef, useState } from 'react'
import { useLocation } from 'react-router-dom'
import { api, type Item, type Provider, type TryOnJob } from '../api'
import { CATEGORY_LABEL, ErrorNote, ItemImage, PageTitle, Spinner } from '../components/ui'
import { useSession, useUser } from '../session'

const PROVIDERS: Record<Provider, { label: string; note: string }> = {
  overlay: { label: 'Quick preview', note: 'Seconds on any computer. Places your garments on your body using pose detection.' },
  diffusion: { label: 'Diffusion (realistic)', note: 'Stable Diffusion re-draws the clothing area. Needs the try-on extras; a GPU is strongly recommended.' },
  idm_vton: { label: 'IDM-VTON (hosted)', note: 'Garment-specific diffusion model on Hugging Face. Top or dress only; may queue.' },
}

export default function TryOn() {
  const user = useUser()
  const { health } = useSession()
  const location = useLocation()
  const preset = (location.state as { itemIds?: string[] } | null)?.itemIds ?? []
  const [items, setItems] = useState<Item[]>([])
  const [selected, setSelected] = useState<string[]>(preset)
  const [photo, setPhoto] = useState<File | null>(null)
  const [preview, setPreview] = useState<string | null>(null)
  const [provider, setProvider] = useState<Provider>(health?.tryon ?? 'overlay')
  const [job, setJob] = useState<TryOnJob | null>(null)
  const [error, setError] = useState<string | null>(null)
  const fileRef = useRef<HTMLInputElement>(null)

  useEffect(() => {
    api.items(user.id).then(setItems)
  }, [user.id])

  useEffect(() => {
    if (!photo) return
    const url = URL.createObjectURL(photo)
    setPreview(url)
    return () => URL.revokeObjectURL(url)
  }, [photo])

  useEffect(() => {
    if (!job || job.status === 'done' || job.status === 'failed') return
    const t = setTimeout(() => api.tryOnStatus(job.id).then(setJob).catch((e: Error) => setError(e.message)), 1000)
    return () => clearTimeout(t)
  }, [job])

  async function start() {
    if (!photo) return
    setError(null)
    try {
      setJob(await api.startTryOn(user.id, photo, selected, provider))
    } catch (e) {
      setError((e as Error).message)
    }
  }

  const busy = job != null && (job.status === 'queued' || job.status === 'running')

  return (
    <div>
      <PageTitle kicker="Virtual try-on" title="See it on you first">
        Upload a photo of yourself standing (head to knees at least), choose the pieces, and preview the look.
      </PageTitle>

      <div className="grid gap-8 lg:grid-cols-[1fr_1.2fr]">
        <section className="space-y-6">
          <div>
            <p className="label mb-2">1 · Your photo</p>
            <button onClick={() => fileRef.current?.click()} className="card flex h-72 w-full items-center justify-center overflow-hidden border-dashed hover:border-ink">
              {preview ? <img src={preview} className="h-full w-full object-contain" alt="you" /> : <span className="text-sm text-muted">Choose a photo</span>}
            </button>
            <input ref={fileRef} type="file" accept="image/*" hidden onChange={(e) => e.target.files?.[0] && setPhoto(e.target.files[0])} />
            <p className="mt-2 text-xs text-muted">Your photo stays on your Smart-Robe server.</p>
          </div>

          <div>
            <p className="label mb-2">2 · Pieces ({selected.length})</p>
            <div className="grid max-h-72 grid-cols-4 gap-2 overflow-y-auto pr-1">
              {items.map((it) => {
                const on = selected.includes(it.id)
                return (
                  <button
                    key={it.id}
                    title={`${it.name} · ${CATEGORY_LABEL[it.category]}`}
                    onClick={() => setSelected((s) => (on ? s.filter((x) => x !== it.id) : [...s, it.id]))}
                    className={`card overflow-hidden ${on ? 'border-forest ring-2 ring-forest' : 'hover:border-ink'}`}
                  >
                    <ItemImage item={it} className="aspect-square" />
                  </button>
                )
              })}
            </div>
          </div>

          <div>
            <p className="label mb-2">3 · Renderer</p>
            <div className="space-y-2">
              {(Object.keys(PROVIDERS) as Provider[]).map((p) => (
                <label key={p} className={`card flex cursor-pointer gap-3 px-4 py-3 ${provider === p ? 'border-forest' : ''}`}>
                  <input type="radio" name="provider" checked={provider === p} onChange={() => setProvider(p)} className="mt-1 accent-forest" />
                  <span>
                    <span className="block text-sm font-medium">{PROVIDERS[p].label}</span>
                    <span className="text-xs text-muted">{PROVIDERS[p].note}</span>
                  </span>
                </label>
              ))}
            </div>
          </div>

          {error && <ErrorNote>{error}</ErrorNote>}
          <button className="btn-primary" disabled={!photo || selected.length === 0 || busy} onClick={start}>
            {busy ? 'Rendering…' : 'Try it on'}
          </button>
        </section>

        <section className="card flex min-h-[28rem] items-center justify-center overflow-hidden p-4">
          {!job && <p className="text-sm text-muted">Your result appears here.</p>}
          {busy && <Spinner label={job!.status === 'queued' ? 'Waiting for the renderer…' : 'Fitting the outfit to your pose…'} />}
          {job?.status === 'failed' && <ErrorNote>Try-on failed: {job.error}</ErrorNote>}
          {job?.status === 'done' && job.result_url && (
            <div className="grid w-full gap-3 sm:grid-cols-2">
              <figure>
                <img src={job.photo_url} className="w-full rounded-lg" alt="before" />
                <figcaption className="label mt-1">Before</figcaption>
              </figure>
              <figure>
                <img src={job.result_url} className="w-full rounded-lg" alt="try-on result" />
                <figcaption className="label mt-1">
                  {PROVIDERS[job.provider as Provider]?.label ?? job.provider}
                  {' · '}
                  <a className="underline" href={job.result_url} download>
                    download
                  </a>
                </figcaption>
              </figure>
            </div>
          )}
        </section>
      </div>
    </div>
  )
}
