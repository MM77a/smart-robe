import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api, type Occasion, type QuizAnswers } from '../api'
import { ColorDot, ErrorNote, PageTitle } from '../components/ui'
import { useSession, useUser } from '../session'

function toggle<T>(list: T[], v: T, max: number): T[] {
  if (list.includes(v)) return list.filter((x) => x !== v)
  return list.length >= max ? list : [...list, v]
}

export default function Quiz() {
  const { meta, setUser } = useSession()
  const user = useUser()
  const nav = useNavigate()
  const [a, setA] = useState<QuizAnswers>(
    user.quiz ?? { styles: [], colors: [], occasions: [], description: '' },
  )
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  if (!meta) return null
  const q = meta.quiz

  async function submit() {
    setBusy(true)
    setError(null)
    try {
      setUser(await api.submitQuiz(user.id, a))
      nav('/')
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="max-w-3xl">
      <PageTitle kicker="Style test" title={user.archetype ? `Your style: ${user.archetype}` : 'Tell us how you like to dress'}>
        Your answers become a starting taste profile in the same space the AI uses to read your clothes. After that,
        it keeps learning from what you like and wear.
      </PageTitle>

      <section className="mb-10">
        <h2 className="mb-1 font-medium">{q.styles.question}</h2>
        <p className="mb-4 text-sm text-muted">{a.styles.length}/{q.styles.max} chosen</p>
        <div className="grid gap-3 sm:grid-cols-2">
          {Object.entries(q.styles.options).map(([key, desc]) => {
            const on = a.styles.includes(key)
            return (
              <button
                key={key}
                onClick={() => setA({ ...a, styles: toggle(a.styles, key, q.styles.max) })}
                className={`card px-4 py-3 text-left transition ${on ? 'border-forest ring-2 ring-forest' : 'hover:border-ink'}`}
              >
                <span className="block font-medium capitalize">{key}</span>
                <span className="text-sm text-muted">{desc}</span>
              </button>
            )
          })}
        </div>
      </section>

      <section className="mb-10">
        <h2 className="mb-4 font-medium">{q.colors.question}</h2>
        <div className="flex flex-wrap gap-2">
          {Object.entries(meta.colors).map(([name, rgb]) => (
            <button
              key={name}
              className={a.colors.includes(name) ? 'chip-on' : 'chip'}
              onClick={() => setA({ ...a, colors: toggle(a.colors, name, q.colors.max) })}
            >
              <span className="flex items-center gap-2 capitalize">
                <ColorDot rgb={rgb} /> {name}
              </span>
            </button>
          ))}
        </div>
      </section>

      <section className="mb-10">
        <h2 className="mb-4 font-medium">{q.occasions.question}</h2>
        <div className="flex flex-wrap gap-2">
          {(Object.entries(q.occasions.options) as [Occasion, string][]).map(([key, label]) => (
            <button
              key={key}
              className={a.occasions.includes(key) ? 'chip-on' : 'chip'}
              onClick={() => setA({ ...a, occasions: toggle(a.occasions, key, q.occasions.max) })}
            >
              {label}
            </button>
          ))}
        </div>
      </section>

      <section className="mb-10">
        <h2 className="mb-4 font-medium">{q.description.question}</h2>
        <input
          className="input"
          maxLength={200}
          placeholder="e.g. relaxed linen in earthy tones, white sneakers"
          value={a.description}
          onChange={(e) => setA({ ...a, description: e.target.value })}
        />
      </section>

      {error && <div className="mb-4"><ErrorNote>{error}</ErrorNote></div>}
      <button className="btn-primary" disabled={busy || a.styles.length === 0} onClick={submit}>
        {busy ? 'Building your profile…' : user.quiz ? 'Update profile' : 'Build my profile'}
      </button>
    </div>
  )
}
