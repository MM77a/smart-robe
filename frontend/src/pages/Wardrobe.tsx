import { useEffect, useRef, useState, type DragEvent } from 'react'
import { api, type Category, type Item } from '../api'
import { CATEGORY_LABEL, ColorDot, Empty, ErrorNote, ItemImage, LEVELS, PageTitle, Spinner } from '../components/ui'
import { useSession, useUser } from '../session'

export default function Wardrobe() {
  const user = useUser()
  const { meta, health } = useSession()
  const [items, setItems] = useState<Item[] | null>(null)
  const [filter, setFilter] = useState<Category | 'all'>('all')
  const [category, setCategory] = useState<Category | ''>('')
  const [queue, setQueue] = useState<string[]>([])
  const [error, setError] = useState<string | null>(null)
  const [editing, setEditing] = useState<Item | null>(null)
  const [drag, setDrag] = useState(false)
  const fileRef = useRef<HTMLInputElement>(null)
  const autoTagging = health?.embedder === 'clip'

  useEffect(() => {
    api.items(user.id).then(setItems).catch((e: Error) => setError(e.message))
  }, [user.id])

  async function upload(files: FileList | File[]) {
    setError(null)
    for (const file of Array.from(files)) {
      if (!file.type.startsWith('image/')) continue
      setQueue((q) => [...q, file.name])
      try {
        const item = await api.uploadItem(user.id, file, category || undefined)
        setItems((list) => [item, ...(list ?? [])])
      } catch (e) {
        setError(`${file.name}: ${(e as Error).message}`)
      } finally {
        setQueue((q) => q.filter((n) => n !== file.name))
      }
    }
  }

  function onDrop(e: DragEvent) {
    e.preventDefault()
    setDrag(false)
    upload(e.dataTransfer.files)
  }

  const shown = (items ?? []).filter((i) => filter === 'all' || i.category === filter)
  const counts = (items ?? []).reduce<Record<string, number>>((m, i) => ({ ...m, [i.category]: (m[i.category] ?? 0) + 1 }), {})

  return (
    <div>
      <PageTitle kicker="Wardrobe" title={`${items?.length ?? '…'} pieces`}>
        Photograph a garment laid flat or on a hanger. The background is removed automatically
        {autoTagging ? ' and the AI tags its type, colour, formality and warmth. Fix any tag by clicking the item.' : '. Pick its category below (auto-tagging needs the CLIP model).'}
      </PageTitle>

      <div
        onDragOver={(e) => {
          e.preventDefault()
          setDrag(true)
        }}
        onDragLeave={() => setDrag(false)}
        onDrop={onDrop}
        className={`card mb-8 flex flex-wrap items-center gap-4 border-dashed px-6 py-6 transition ${drag ? 'border-forest bg-sage/10' : ''}`}
      >
        <div className="flex-1">
          <p className="font-medium">Drop photos here</p>
          <p className="text-sm text-muted">JPEG or PNG, several at once is fine.</p>
        </div>
        <select className="input w-auto" value={category} onChange={(e) => setCategory(e.target.value as Category | '')}>
          <option value="">{autoTagging ? 'Detect category' : 'Category: top'}</option>
          {meta?.categories.map((c) => (
            <option key={c} value={c}>
              {CATEGORY_LABEL[c]}
            </option>
          ))}
        </select>
        <button className="btn-primary" onClick={() => fileRef.current?.click()}>
          Choose photos
        </button>
        <input
          ref={fileRef}
          type="file"
          accept="image/*"
          multiple
          hidden
          onChange={(e) => {
            if (e.target.files) upload(e.target.files)
            e.target.value = ''
          }}
        />
        {queue.length > 0 && (
          <div className="w-full">
            <Spinner label={`Cutting out and tagging ${queue.length} photo${queue.length > 1 ? 's' : ''}…`} />
          </div>
        )}
      </div>

      {error && <div className="mb-6"><ErrorNote>{error}</ErrorNote></div>}

      <div className="mb-6 flex flex-wrap gap-2">
        {(['all', ...(meta?.categories ?? [])] as const).map((c) => (
          <button key={c} className={filter === c ? 'chip-on' : 'chip'} onClick={() => setFilter(c)}>
            {c === 'all' ? 'All' : CATEGORY_LABEL[c]} {c === 'all' ? items?.length ?? 0 : counts[c] ?? 0}
          </button>
        ))}
      </div>

      {items == null ? (
        <Spinner />
      ) : shown.length === 0 ? (
        <Empty title="Nothing here yet">Upload a few pieces to start getting outfit ideas.</Empty>
      ) : (
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-5">
          {shown.map((it) => (
            <button key={it.id} onClick={() => setEditing(it)} className="card group overflow-hidden text-left transition hover:border-ink">
              <ItemImage item={it} className="aspect-square" />
              <div className="flex items-center gap-2 px-3 py-2 text-sm">
                <ColorDot rgb={it.color_rgb} />
                <span className="truncate">{it.name || `${it.color} ${it.category}`}</span>
              </div>
              <div className="px-3 pb-3 text-xs text-muted">
                {CATEGORY_LABEL[it.category]} · worn {it.wear_count}×
              </div>
            </button>
          ))}
        </div>
      )}

      {editing && (
        <ItemEditor
          item={editing}
          onClose={() => setEditing(null)}
          onSaved={(it) => {
            setItems((l) => l!.map((x) => (x.id === it.id ? it : x)))
            setEditing(null)
          }}
          onDeleted={(id) => {
            setItems((l) => l!.filter((x) => x.id !== id))
            setEditing(null)
          }}
        />
      )}
    </div>
  )
}

function ItemEditor({
  item,
  onClose,
  onSaved,
  onDeleted,
}: {
  item: Item
  onClose: () => void
  onSaved: (i: Item) => void
  onDeleted: (id: string) => void
}) {
  const { meta } = useSession()
  const [d, setD] = useState({
    name: item.name,
    category: item.category,
    color: item.color in (meta?.colors ?? {}) ? item.color : 'black',
    formality: item.formality,
    warmth: item.warmth,
    price: item.price ?? '',
  })
  const [error, setError] = useState<string | null>(null)
  const tags = item.auto_tags as { category?: Record<string, number> } | null

  async function save() {
    try {
      onSaved(await api.updateItem(item.id, { ...d, price: d.price === '' ? null : Number(d.price) }))
    } catch (e) {
      setError((e as Error).message)
    }
  }

  async function remove() {
    if (!window.confirm('Remove this piece from your wardrobe?')) return
    await api.deleteItem(item.id)
    onDeleted(item.id)
  }

  return (
    <div className="fixed inset-0 z-30 flex justify-end bg-ink/30" onClick={onClose}>
      <aside className="h-full w-full max-w-md overflow-y-auto bg-paper p-6 shadow-xl" onClick={(e) => e.stopPropagation()}>
        <div className="mb-4 flex items-center justify-between">
          <p className="label">Edit piece</p>
          <button className="text-muted hover:text-ink" onClick={onClose}>
            Close
          </button>
        </div>
        <div className="mb-4 grid grid-cols-2 gap-2">
          <img src={item.image_url} className="aspect-square w-full rounded-lg object-cover" alt="original" />
          <ItemImage item={item} className="aspect-square rounded-lg" />
        </div>
        <div className="space-y-4">
          <Field label="Name">
            <input className="input" value={d.name} onChange={(e) => setD({ ...d, name: e.target.value })} />
          </Field>
          <Field label="Category">
            <select className="input" value={d.category} onChange={(e) => setD({ ...d, category: e.target.value as Category })}>
              {meta?.categories.map((c) => (
                <option key={c} value={c}>
                  {CATEGORY_LABEL[c]}
                  {tags?.category?.[c] != null ? ` (AI ${Math.round(tags.category[c] * 100)}%)` : ''}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Colour">
            <select className="input capitalize" value={d.color} onChange={(e) => setD({ ...d, color: e.target.value })}>
              {Object.keys(meta?.colors ?? {}).map((c) => (
                <option key={c}>{c}</option>
              ))}
            </select>
          </Field>
          <Field label="Formality">
            <Levels names={LEVELS.formality} value={d.formality} onChange={(v) => setD({ ...d, formality: v })} />
          </Field>
          <Field label="Warmth">
            <Levels names={LEVELS.warmth} value={d.warmth} onChange={(v) => setD({ ...d, warmth: v })} />
          </Field>
          <Field label="Price (optional, for cost per wear)">
            <input className="input" type="number" min={0} value={d.price} onChange={(e) => setD({ ...d, price: e.target.value })} />
          </Field>
          {item.styles.length > 0 && <p className="text-sm text-muted">AI style read: {item.styles.join(', ')}</p>}
          {error && <ErrorNote>{error}</ErrorNote>}
          <div className="flex gap-2 pt-2">
            <button className="btn-primary" onClick={save}>
              Save
            </button>
            <button className="btn-ghost ml-auto text-clay" onClick={remove}>
              Remove
            </button>
          </div>
        </div>
      </aside>
    </div>
  )
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <label className="block">
      <span className="label mb-1 block">{label}</span>
      {children}
    </label>
  )
}

function Levels({ names, value, onChange }: { names: string[]; value: number; onChange: (v: number) => void }) {
  return (
    <div className="flex gap-2">
      {[1, 2, 3].map((v) => (
        <button type="button" key={v} className={v === value ? 'chip-on' : 'chip'} onClick={() => onChange(v)}>
          {names[v]}
        </button>
      ))}
    </div>
  )
}
