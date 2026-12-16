// Typed client for the Smart-Robe backend (same origin; Vite proxies /api and /media in dev).

export type Category = 'top' | 'bottom' | 'dress' | 'outerwear' | 'shoes'
export type Occasion = 'casual' | 'work' | 'formal' | 'date' | 'sport'
export type EventKind = 'like' | 'dislike' | 'wear' | 'skip'
export type Provider = 'overlay' | 'diffusion_fast' | 'diffusion' | 'idm_vton'

export interface QuizAnswers {
  styles: string[]
  colors: string[]
  occasions: Occasion[]
  description: string
}

export interface User {
  id: string
  name: string
  created_at: string
  quiz: QuizAnswers | null
  archetype: string | null
}

export interface Item {
  id: string
  name: string
  category: Category
  color: string
  color_rgb: number[] | null
  formality: number
  warmth: number
  styles: string[]
  auto_tags: Record<string, unknown> | null
  image_url: string
  cutout_url: string
  price: number | null
  wear_count: number
  last_worn_at: string | null
  created_at: string
}

export interface Outfit {
  items: Item[]
  score: number
  breakdown: Record<string, number>
  reasons: string[]
}

export interface TryOnJob {
  id: string
  status: 'queued' | 'running' | 'done' | 'failed'
  provider: string
  item_ids: string[]
  photo_url: string
  result_url: string | null
  error: string | null
}

export interface Insights {
  total_items: number
  worn_last_30_days: number
  utilization: number
  never_worn: Item[]
  most_worn: Item[]
  by_category: Record<string, number>
  by_color: Record<string, number>
  possible_outfits: number
  total_wears: number
  avg_cost_per_wear: number | null
}

export interface Meta {
  quiz: {
    styles: { question: string; options: Record<string, string>; max: number }
    colors: { question: string; max: number }
    occasions: { question: string; options: Record<Occasion, string>; max: number }
    description: { question: string }
  }
  colors: Record<string, [number, number, number]>
  occasions: Record<Occasion, string>
  archetypes: Record<string, string>
  categories: Category[]
}

export type InspirationSource = 'liked' | 'saved' | 'purchased' | 'worn'

export interface StyleShare {
  style: string
  label: string
  label_zh: string
  share: number
  description?: string
  examples?: string[]
}

export interface Inspiration {
  id: string
  source: InspirationSource
  note: string
  image_url: string
  color: string
  category: string | null
  taken_at: string | null
  created_at: string
  top_styles: StyleShare[]
}

export interface DeckCard {
  id: string
  image_url: string
  color_rgb: number[]
}

export interface DnaPart {
  n_images: number
  styles: StyleShare[]
  confidence: number
  dimensions: { dimension: string; label: string; label_zh: string; poles: string; value: number }[]
  facets: { style: string; label_zh: string; share: number; colors: string[]; examples: string[] }[]
  palette: { color: string; share: number }[]
}

export interface StyleDna {
  model: { mode: string; test_accuracy?: number }
  overall: DnaPart
  wanted: DnaPart
  owned: DnaPart
  compare: {
    gaps: { style: string; label_zh: string; wanted: number; owned: number; gap: number }[]
    near_duplicates: { wanted: string; owned: string; owned_id: string; similarity: number }[]
    recreate: { wanted: string; pieces: { id: string; image_url: string; category: string | null }[] }[]
    distance: number | null
  }
}

export interface Health {
  embedder: string
  segmenter: string
  tryon: Provider
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, init)
  if (!res.ok) {
    let detail = res.statusText
    try {
      const body = await res.json()
      detail = typeof body.detail === 'string' ? body.detail : JSON.stringify(body.detail)
    } catch {
      /* not JSON */
    }
    throw new Error(detail || `Request failed (${res.status})`)
  }
  return res.status === 204 ? (undefined as T) : res.json()
}

const json = (method: string, body: unknown): RequestInit => ({
  method,
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(body),
})

export const api = {
  health: () => request<Health>('/api/health'),
  meta: () => request<Meta>('/api/meta'),
  createUser: (name: string) => request<User>('/api/users', json('POST', { name })),
  getUser: (id: string) => request<User>(`/api/users/${id}`),
  submitQuiz: (id: string, a: QuizAnswers) => request<User>(`/api/users/${id}/quiz`, json('PUT', a)),
  items: (id: string) => request<Item[]>(`/api/users/${id}/items`),
  uploadItem: (id: string, file: File, category?: Category, name?: string, price?: number) => {
    const fd = new FormData()
    fd.append('file', file)
    if (category) fd.append('category', category)
    if (name) fd.append('name', name)
    if (price != null && !Number.isNaN(price)) fd.append('price', String(price))
    return request<Item>(`/api/users/${id}/items`, { method: 'POST', body: fd })
  },
  updateItem: (itemId: string, patch: Partial<Pick<Item, 'name' | 'category' | 'color' | 'formality' | 'warmth' | 'price'>>) =>
    request<Item>(`/api/items/${itemId}`, json('PATCH', patch)),
  deleteItem: (itemId: string) => request<void>(`/api/items/${itemId}`, { method: 'DELETE' }),
  outfits: (id: string, occasion: Occasion, tempC: number | null, rain: boolean, k = 3) => {
    const q = new URLSearchParams({ occasion, rain: String(rain), k: String(k) })
    if (tempC != null) q.set('temp_c', String(tempC))
    return request<Outfit[]>(`/api/users/${id}/outfits?${q}`)
  },
  event: (id: string, kind: EventKind, itemIds: string[], context?: Record<string, unknown>) =>
    request<{ id: number }>(`/api/users/${id}/events`, json('POST', { kind, item_ids: itemIds, context })),
  insights: (id: string) => request<Insights>(`/api/users/${id}/insights`),
  startTryOn: (id: string, photo: File, itemIds: string[], provider?: Provider) => {
    const fd = new FormData()
    fd.append('photo', photo)
    fd.append('item_ids', JSON.stringify(itemIds))
    if (provider) fd.append('provider', provider)
    return request<TryOnJob>(`/api/users/${id}/tryon`, { method: 'POST', body: fd })
  },
  tryOnStatus: (jobId: string) => request<TryOnJob>(`/api/tryon/${jobId}`),
  deck: () => request<DeckCard[]>('/api/deck'),
  likeCard: (id: string, cardId: string) => request<Inspiration>(`/api/users/${id}/deck/${cardId}`, { method: 'POST' }),
  inspirations: (id: string) => request<Inspiration[]>(`/api/users/${id}/inspirations`),
  addInspiration: (id: string, file: File, source: InspirationSource) => {
    const fd = new FormData()
    fd.append('file', file)
    fd.append('source', source)
    return request<Inspiration>(`/api/users/${id}/inspirations`, { method: 'POST', body: fd })
  },
  deleteInspiration: (inspirationId: string) => request<void>(`/api/inspirations/${inspirationId}`, { method: 'DELETE' }),
  styleDna: (id: string) => request<StyleDna>(`/api/users/${id}/style-dna`),
}

// Current conditions from Open-Meteo (free, no key). Returns null when location is unavailable.
export async function currentWeather(): Promise<{ tempC: number; rain: boolean } | null> {
  if (!('geolocation' in navigator)) return null
  const pos = await new Promise<GeolocationPosition | null>((resolve) =>
    navigator.geolocation.getCurrentPosition(resolve, () => resolve(null), { timeout: 6000, maximumAge: 3_600_000 }),
  )
  if (!pos) return null
  const { latitude, longitude } = pos.coords
  const url = `https://api.open-meteo.com/v1/forecast?latitude=${latitude.toFixed(2)}&longitude=${longitude.toFixed(2)}&current=temperature_2m,precipitation`
  try {
    const res = await fetch(url)
    const data = await res.json()
    return { tempC: Math.round(data.current.temperature_2m), rain: data.current.precipitation > 0.1 }
  } catch {
    return null
  }
}
