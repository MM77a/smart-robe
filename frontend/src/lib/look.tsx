// Shared visual language: style colours, colour maths, icons and small building blocks.
import type { ReactNode, SVGProps } from 'react'

/** One colour per style label (the 16 labels of the Style DNA model). */
export const STYLE_COLOR: Record<string, string> = {
  minimal: '#EDE6DA',
  classic: '#C9B79C',
  clean_casual: '#9FB4C7',
  street: '#E4572E',
  sporty: '#2D6CDF',
  natural: '#8A9A5B',
  feminine: '#E8A0A8',
  sweet: '#F2A7C3',
  dreamy: '#C7B8EA',
  elegant: '#5B1E24',
  retro: '#B4533F',
  edgy: '#7E6BC4',
  glam: '#D4A017',
  avant_garde: '#3B3B3B',
  ethnic: '#C77D3A',
  lolita: '#F7C8D8',
}

export const rgbCss = (rgb?: number[] | null, alpha = 1) =>
  rgb && rgb.length >= 3 ? `rgb(${rgb[0]} ${rgb[1]} ${rgb[2]} / ${alpha})` : `rgb(201 183 156 / ${alpha})`

export function hexToRgb(hex: string): number[] {
  const h = hex.replace('#', '')
  return [0, 2, 4].map((i) => parseInt(h.slice(i, i + 2), 16))
}

/** Relative luminance 0..1. */
export function luminance(rgb: number[]): number {
  const [r, g, b] = rgb.map((v) => {
    const c = v / 255
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4
  })
  return 0.2126 * r + 0.7152 * g + 0.0722 * b
}

/** Ink that reads on a field of this colour. */
export const inkOn = (rgb?: number[] | null) => (rgb && luminance(rgb) < 0.32 ? '#F3EEE6' : '#0E0D0C')

/** A softer, deeper version of a garment colour, used as a full-screen field. */
export function fieldFrom(rgb?: number[] | null): number[] {
  const c = rgb && rgb.length >= 3 ? rgb : [201, 183, 156]
  const l = luminance(c)
  // lift very dark colours and calm very light ones so the cut-out still stands out
  const t = l < 0.05 ? 0.18 : l > 0.75 ? -0.12 : 0
  return c.map((v) => Math.round(t >= 0 ? v + (255 - v) * t : v * (1 + t)))
}

type IconProps = SVGProps<SVGSVGElement> & { size?: number }
const base = (size: number, rest: SVGProps<SVGSVGElement>) => ({
  width: size,
  height: size,
  fill: 'none',
  stroke: 'currentColor',
  strokeWidth: 1.7,
  strokeLinecap: 'round' as const,
  strokeLinejoin: 'round' as const,
  'aria-hidden': true,
  ...rest,
})

export const Icon = {
  Heart: ({ size = 28, ...p }: IconProps) => (
    <svg viewBox="0 0 24 24" {...base(size, p)} fill="currentColor" stroke="none">
      <path d="M12 20C4 14 2 10 4.5 6.5 7 3.5 10.5 4.5 12 7.5c1.5-3 5-4 7.5-1 2.5 3.5.5 7.5-7.5 13.5Z" />
    </svg>
  ),
  X: ({ size = 22, ...p }: IconProps) => (
    <svg viewBox="0 0 22 22" {...base(size, p)}>
      <path d="M5 5l12 12M17 5 5 17" />
    </svg>
  ),
  Undo: ({ size = 22, ...p }: IconProps) => (
    <svg viewBox="0 0 22 22" {...base(size, p)}>
      <path d="M7 5 3 9l4 4M3 9h10c3.5 0 6 2.5 6 5.5S16.5 19 13 19H9" />
    </svg>
  ),
  Plus: ({ size = 22, ...p }: IconProps) => (
    <svg viewBox="0 0 22 22" {...base(size, p)}>
      <path d="M11 4v14M4 11h14" />
    </svg>
  ),
  Check: ({ size = 22, ...p }: IconProps) => (
    <svg viewBox="0 0 20 20" {...base(size, p)}>
      <path d="m4 10.5 4.5 4.5L16 5.5" />
    </svg>
  ),
  Left: ({ size = 20, ...p }: IconProps) => (
    <svg viewBox="0 0 20 20" {...base(size, p)}>
      <path d="M12 4 6 10l6 6" />
    </svg>
  ),
  Right: ({ size = 20, ...p }: IconProps) => (
    <svg viewBox="0 0 20 20" {...base(size, p)}>
      <path d="m8 4 6 6-6 6" />
    </svg>
  ),
  Hanger: ({ size = 32, ...p }: IconProps) => (
    <svg viewBox="0 0 34 34" {...base(size, p)}>
      <path d="M17 8a3 3 0 1 1 3 3c-2 .5-3 1.5-3 3L4 24h26L17 14" />
    </svg>
  ),
  Camera: ({ size = 24, ...p }: IconProps) => (
    <svg viewBox="0 0 24 24" {...base(size, p)}>
      <path d="M4 8h3l2-3h6l2 3h3v11H4z" />
      <circle cx="12" cy="13" r="3.5" />
    </svg>
  ),
  Bag: ({ size = 22, ...p }: IconProps) => (
    <svg viewBox="0 0 22 22" {...base(size, p)}>
      <path d="M4 7h14l-1 12H5zM8 7a3 3 0 0 1 6 0" />
    </svg>
  ),
  Bookmark: ({ size = 22, ...p }: IconProps) => (
    <svg viewBox="0 0 22 22" {...base(size, p)}>
      <path d="M6 3h10v16l-5-4-5 4z" />
    </svg>
  ),
  Trash: ({ size = 20, ...p }: IconProps) => (
    <svg viewBox="0 0 20 20" {...base(size, p)}>
      <path d="M4 6h12M8 6V4h4v2M6 6l1 11h6l1-11" />
    </svg>
  ),
  Rain: ({ size = 26, ...p }: IconProps) => (
    <svg viewBox="0 0 26 26" {...base(size, p)}>
      <path d="M7 15a5 5 0 0 1 1-9.8 6 6 0 0 1 11.4 2.3 4 4 0 0 1-.4 7.5Z" />
      <path d="m9 18-1 3m5-3-1 3m5-3-1 3" />
    </svg>
  ),
  Sun: ({ size = 26, ...p }: IconProps) => (
    <svg viewBox="0 0 26 26" {...base(size, p)}>
      <circle cx="13" cy="13" r="4.5" />
      <path d="M13 3v2.5M13 20.5V23M3 13h2.5M20.5 13H23M5.9 5.9l1.8 1.8M18.3 18.3l1.8 1.8M5.9 20.1l1.8-1.8M18.3 7.7l1.8-1.8" />
    </svg>
  ),
  Sparkle: ({ size = 22, ...p }: IconProps) => (
    <svg viewBox="0 0 22 22" {...base(size, p)}>
      <path d="M11 2c.8 4.6 3.4 7.2 8 8-4.6.8-7.2 3.4-8 8-.8-4.6-3.4-7.2-8-8 4.6-.8 7.2-3.4 8-8Z" />
    </svg>
  ),
}

/** Full-screen stage: a colour field with a slow-drifting light, content on top. */
export function Stage({
  field,
  glow,
  children,
  className = '',
}: {
  field: string
  glow?: string
  children: ReactNode
  className?: string
}) {
  return (
    <div
      className={`relative min-h-full overflow-hidden transition-colors duration-700 ${className}`}
      style={{ background: field }}
    >
      {glow && (
        <div
          aria-hidden
          className="drift pointer-events-none absolute -top-[30%] left-1/2 aspect-square w-[140%] max-w-[900px] -translate-x-1/2 rounded-full opacity-60 transition-[background] duration-700"
          style={{ background: `radial-gradient(circle, ${glow} 0%, transparent 62%)` }}
        />
      )}
      <div className="relative mx-auto flex min-h-full max-w-[520px] flex-col px-5 pb-28 pt-6">{children}</div>
    </div>
  )
}

/** Hairline-and-dot progress for loading states, no words. */
export function Pulse({ color = 'currentColor' }: { color?: string }) {
  return (
    <div className="flex justify-center gap-2 py-16" role="status" aria-label="加载中">
      {[0, 1, 2].map((i) => (
        <span
          key={i}
          className="h-2 w-2 animate-bounce rounded-full"
          style={{ background: color, animationDelay: `${i * 0.15}s` }}
        />
      ))}
    </div>
  )
}

export function Toast({ children }: { children: ReactNode }) {
  return (
    <div className="rise fixed inset-x-0 top-4 z-50 mx-auto w-fit max-w-[90vw] rounded-full bg-bone px-5 py-2 text-sm text-ink shadow-xl">
      {children}
    </div>
  )
}
