import type { ReactNode } from 'react'
import type { Item } from '../api'

export function Spinner({ label }: { label?: string }) {
  return (
    <div className="flex items-center gap-3 text-sm text-muted">
      <span className="h-4 w-4 animate-spin rounded-full border-2 border-line border-t-forest" />
      {label}
    </div>
  )
}

export function ErrorNote({ children }: { children: ReactNode }) {
  return <div className="rounded-lg border border-clay/40 bg-clay/10 px-4 py-3 text-sm text-clay">{children}</div>
}

export function ColorDot({ rgb, size = 12 }: { rgb?: number[] | null; size?: number }) {
  const bg = rgb ? `rgb(${rgb.join(',')})` : '#ccc'
  return <span className="inline-block shrink-0 rounded-full ring-1 ring-black/10" style={{ width: size, height: size, background: bg }} />
}

export function ItemImage({ item, className = '' }: { item: Item; className?: string }) {
  return (
    <div className={`checker flex items-center justify-center overflow-hidden ${className}`}>
      <img src={item.cutout_url} alt={item.name || item.category} className="max-h-full max-w-full object-contain p-2" loading="lazy" />
    </div>
  )
}

export function PageTitle({ kicker, title, children }: { kicker?: string; title: string; children?: ReactNode }) {
  return (
    <header className="mb-8">
      {kicker && <p className="label mb-2">{kicker}</p>}
      <h1 className="font-display text-4xl leading-tight tracking-tight">{title}</h1>
      {children && <div className="mt-3 max-w-2xl text-muted">{children}</div>}
    </header>
  )
}

export function Empty({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="card flex flex-col items-center gap-3 px-6 py-14 text-center">
      <p className="font-display text-xl">{title}</p>
      <div className="max-w-md text-sm text-muted">{children}</div>
    </div>
  )
}

export const CATEGORY_LABEL: Record<string, string> = {
  top: 'Top',
  bottom: 'Bottom',
  dress: 'Dress',
  outerwear: 'Outer layer',
  shoes: 'Shoes',
}

export const LEVELS = {
  formality: ['', 'Casual', 'Smart casual', 'Formal'],
  warmth: ['', 'Light', 'Mid', 'Warm'],
}
