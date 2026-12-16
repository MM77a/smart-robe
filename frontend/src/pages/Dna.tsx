import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, type DnaPart, type StyleDna } from '../api'
import { Icon, Pulse, STYLE_COLOR } from '../lib/look'
import { useUser } from '../session'

const ENDS: Record<string, [string, string]> = {
  line: ['曲', '直'],
  volume: ['轻', '重'],
  energy: ['静', '动'],
  color_tone: ['柔', '烈'],
  formality: ['闲', '正'],
}
const VIEWS = [
  ['overall', '全部'],
  ['wanted', '想要'],
  ['owned', '已有'],
] as const

function petalPath(len: number, w: number) {
  const r0 = 30
  return `M0 ${-r0} C ${w} ${-r0 - len * 0.35}, ${w * 0.7} ${-r0 - len * 0.9}, 0 ${-r0 - len} C ${-w * 0.7} ${-r0 - len * 0.9}, ${-w} ${-r0 - len * 0.35}, 0 ${-r0} Z`
}

export default function Dna() {
  const user = useUser()
  const [dna, setDna] = useState<StyleDna | null>(null)
  const [view, setView] = useState<'overall' | 'wanted' | 'owned'>('overall')
  const [sel, setSel] = useState(0)

  useEffect(() => {
    api.styleDna(user.id).then(setDna)
  }, [user.id])

  if (!dna) return <Pulse />
  const part: DnaPart = dna[view]
  const styles = part.styles.slice(0, 8)
  const max = Math.max(...styles.map((s) => s.share), 0.01)
  const cur = styles[Math.min(sel, styles.length - 1)]
  const color = cur ? (STYLE_COLOR[cur.style] ?? '#C9B79C') : '#C9B79C'

  return (
    <div className="relative min-h-full overflow-hidden bg-ink">
      <div
        aria-hidden
        className="drift pointer-events-none absolute left-1/2 top-[-6%] aspect-square w-[160%] max-w-[900px] -translate-x-1/2 rounded-full opacity-40 transition-[background] duration-700"
        style={{ background: `radial-gradient(circle, ${color} 0%, transparent 60%)` }}
      />
      <div className="relative mx-auto flex max-w-[520px] flex-col px-5 pb-32 pt-6">
        <header className="flex items-center justify-between">
          <div className="flex rounded-full bg-bone/10 p-1">
            {VIEWS.map(([k, label]) => (
              <button
                key={k}
                onClick={() => {
                  setView(k)
                  setSel(0)
                }}
                className={`h-10 rounded-full px-4 text-sm transition ${view === k ? 'bg-bone text-ink' : 'text-bone/70'}`}
              >
                {label}
              </button>
            ))}
          </div>
          <Link to="/taste" aria-label="继续刷卡片" className="orb">
            <Icon.Heart size={20} />
          </Link>
        </header>

        {part.n_images === 0 ? (
          <Link to="/taste" className="mt-32 flex flex-col items-center gap-6 text-bone/70">
            <span className="orb-solid bg-bone text-ink">
              <Icon.Heart size={30} />
            </span>
          </Link>
        ) : (
          <>
            <svg viewBox="-210 -210 420 420" className="mx-auto mt-2 w-full max-w-[420px]" role="img" aria-label="风格花瓣：每片是一种风格，越长占比越大">
              <circle r="170" fill="none" stroke="#F3EEE6" strokeOpacity="0.08" />
              <circle r="105" fill="none" stroke="#F3EEE6" strokeOpacity="0.06" />
              {styles.map((s, i) => {
                const len = 40 + (s.share / max) * 135 + (i === sel ? 14 : 0)
                const w = 16 + (s.share / max) * 30
                return (
                  <g key={s.style} transform={`rotate(${(i * 360) / styles.length})`}>
                    <path
                      d={petalPath(len, w)}
                      fill={STYLE_COLOR[s.style] ?? '#C9B79C'}
                      fillOpacity={i === sel ? 1 : 0.5}
                      className="cursor-pointer transition-all duration-500"
                      onClick={() => setSel(i)}
                    />
                  </g>
                )
              })}
              <circle r="38" fill="#0E0D0C" />
              <text y="12" textAnchor="middle" fill="#F3EEE6" fontSize="34" className="serif">
                {cur ? Math.round(cur.share * 100) : 0}%
              </text>
            </svg>

            <div className="mt-2 flex flex-wrap justify-center gap-2.5">
              {styles.map((s, i) => (
                <button
                  key={s.style}
                  onClick={() => setSel(i)}
                  aria-label={s.label_zh}
                  className="h-8 w-8 rounded-full transition"
                  style={{ background: STYLE_COLOR[s.style], outline: i === sel ? '2px solid #F3EEE6' : 'none', outlineOffset: 3 }}
                />
              ))}
            </div>
            <p className="serif mt-4 text-center text-4xl italic">{cur?.label_zh}</p>

            <div className="relative mx-auto mt-4 h-40 w-full max-w-[360px]">
              {(cur?.examples ?? []).map((src, j, arr) => (
                <img
                  key={src + j}
                  src={src}
                  alt=""
                  className="rise absolute top-2 h-36 w-28 rounded-2xl bg-bone/5 object-contain p-2 drop-shadow-[0_10px_14px_rgba(0,0,0,.5)]"
                  style={{
                    left: `calc(50% - 56px + ${(j - (arr.length - 1) / 2) * 96}px)`,
                    transform: `rotate(${(j - (arr.length - 1) / 2) * 9}deg)`,
                    animationDelay: `${j * 0.08}s`,
                  }}
                />
              ))}
            </div>

            <div className="mt-8 flex flex-col gap-4">
              {part.dimensions.map((d) => {
                const [l, r] = ENDS[d.dimension] ?? ['-', '+']
                return (
                  <div key={d.dimension} className="grid grid-cols-[18px_1fr_18px] items-center gap-3 text-xs text-bone/70" title={d.label_zh}>
                    <span>{l}</span>
                    <div className="relative h-px bg-bone/30">
                      <span
                        className="absolute -top-[6px] h-3 w-3 -translate-x-1/2 rounded-full transition-all duration-700"
                        style={{ left: `${((d.value + 1) / 2) * 100}%`, background: color }}
                      />
                    </div>
                    <span className="text-right">{r}</span>
                  </div>
                )
              })}
            </div>

            {view === 'overall' && dna.compare.gaps.length > 0 && (
              <section className="mt-12" aria-label="想要与已有的差距">
                {(
                  [
                    ['想要', dna.wanted],
                    ['已有', dna.owned],
                  ] as const
                ).map(([label, p]) => (
                  <div key={label} className="mb-2 grid grid-cols-[32px_1fr] items-center gap-3 text-xs text-bone/60">
                    <span>{label}</span>
                    <div className="flex h-3 overflow-hidden rounded-full">
                      {p.styles.slice(0, 6).map((s) => (
                        <span key={s.style} style={{ flexGrow: s.share, background: STYLE_COLOR[s.style] }} />
                      ))}
                    </div>
                  </div>
                ))}
                <p className="serif mt-3 text-center text-2xl italic">
                  {Math.round((1 - (dna.compare.distance ?? 0)) * 100)}% match
                </p>
              </section>
            )}
          </>
        )}
      </div>
    </div>
  )
}
