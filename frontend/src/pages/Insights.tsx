import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, type Insights as Data } from '../api'
import { CATEGORY_LABEL, ColorDot, Empty, ItemImage, PageTitle, Spinner } from '../components/ui'
import { useSession, useUser } from '../session'

export default function Insights() {
  const user = useUser()
  const { meta } = useSession()
  const [d, setD] = useState<Data | null>(null)

  useEffect(() => {
    api.insights(user.id).then(setD)
  }, [user.id])

  if (!d) return <Spinner />
  if (d.total_items === 0) {
    return (
      <Empty title="No pieces yet">
        Add clothes in your <Link className="underline" to="/wardrobe">Wardrobe</Link> to see how much of it you really use.
      </Empty>
    )
  }

  const pct = Math.round(d.utilization * 100)
  const colors = Object.entries(d.by_color).sort((a, b) => b[1] - a[1])

  return (
    <div>
      <PageTitle kicker="Impact" title="Every item used more. Better. Longer.">
        Fashion is one of the most polluting industries, and the most sustainable garment is the one you already own.
        Here is how much of your wardrobe is actually working for you.
      </PageTitle>

      <div className="mb-10 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Stat label="Worn in the last 30 days" value={`${pct}%`} sub={`${d.worn_last_30_days} of ${d.total_items} pieces`}>
          <div className="mt-3 h-2 overflow-hidden rounded-full bg-line">
            <div className="h-full rounded-full bg-forest" style={{ width: `${pct}%` }} />
          </div>
        </Stat>
        <Stat label="Outfits you can already make" value={d.possible_outfits.toLocaleString()} sub="without buying anything" />
        <Stat label="Times worn (logged)" value={String(d.total_wears)} sub="via “Wear today”" />
        <Stat
          label="Average cost per wear"
          value={d.avg_cost_per_wear != null ? d.avg_cost_per_wear.toFixed(2) : '—'}
          sub={d.avg_cost_per_wear != null ? 'falls every time you re-wear' : 'add prices to pieces to see this'}
        />
      </div>

      <div className="grid gap-8 lg:grid-cols-[2fr_1fr]">
        <section>
          <h2 className="mb-1 font-display text-2xl">Waiting to be worn</h2>
          <p className="mb-4 text-sm text-muted">Today's suggestions give these pieces a gentle boost.</p>
          {d.never_worn.length === 0 ? (
            <p className="text-sm text-muted">Every piece has been worn at least once. Lovely.</p>
          ) : (
            <div className="grid grid-cols-3 gap-3 sm:grid-cols-4">
              {d.never_worn.map((it) => (
                <div key={it.id} className="card overflow-hidden">
                  <ItemImage item={it} className="aspect-square" />
                  <p className="truncate px-2 py-1.5 text-xs">{it.name || it.category}</p>
                </div>
              ))}
            </div>
          )}
          {d.most_worn.length > 0 && (
            <>
              <h2 className="mb-4 mt-10 font-display text-2xl">Your workhorses</h2>
              <ul className="space-y-2">
                {d.most_worn.map((it) => (
                  <li key={it.id} className="card flex items-center gap-3 p-2 pr-4">
                    <ItemImage item={it} className="h-12 w-12 rounded-lg" />
                    <span className="flex-1 text-sm">{it.name || it.category}</span>
                    <span className="text-sm text-muted">{it.wear_count}×</span>
                  </li>
                ))}
              </ul>
            </>
          )}
        </section>
        <aside className="space-y-8">
          <div>
            <h2 className="label mb-3">By category</h2>
            {Object.entries(d.by_category).map(([c, n]) => (
              <Bar key={c} label={CATEGORY_LABEL[c] ?? c} n={n} total={d.total_items} />
            ))}
          </div>
          <div>
            <h2 className="label mb-3">Palette</h2>
            {colors.map(([c, n]) => (
              <Bar key={c} label={c} n={n} total={d.total_items} dot={meta?.colors[c]} />
            ))}
          </div>
        </aside>
      </div>
    </div>
  )
}

function Stat({ label, value, sub, children }: { label: string; value: string; sub: string; children?: React.ReactNode }) {
  return (
    <div className="card p-5">
      <p className="label">{label}</p>
      <p className="mt-2 font-display text-4xl">{value}</p>
      <p className="text-sm text-muted">{sub}</p>
      {children}
    </div>
  )
}

function Bar({ label, n, total, dot }: { label: string; n: number; total: number; dot?: number[] }) {
  return (
    <div className="mb-2 flex items-center gap-3 text-sm">
      <span className="flex w-28 items-center gap-2 capitalize">
        {dot && <ColorDot rgb={dot} />}
        {label}
      </span>
      <div className="h-2 flex-1 overflow-hidden rounded-full bg-line">
        <div className="h-full rounded-full bg-sage" style={{ width: `${(n / total) * 100}%` }} />
      </div>
      <span className="w-6 text-right text-muted">{n}</span>
    </div>
  )
}
