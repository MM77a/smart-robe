import { useState, type FormEvent } from 'react'
import { api } from '../api'
import { ErrorNote } from '../components/ui'
import { useSession } from '../session'

export default function Welcome() {
  const { setUser } = useSession()
  const [name, setName] = useState('')
  const [existing, setExisting] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function create(e: FormEvent) {
    e.preventDefault()
    setBusy(true)
    setError(null)
    try {
      setUser(await api.createUser(name.trim()))
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setBusy(false)
    }
  }

  async function open(e: FormEvent) {
    e.preventDefault()
    setError(null)
    try {
      setUser(await api.getUser(existing.trim()))
    } catch {
      setError('No profile with that id.')
    }
  }

  return (
    <div className="grid min-h-screen lg:grid-cols-2">
      <section className="flex flex-col justify-between bg-forest p-10 text-paper lg:p-16">
        <span className="font-display text-2xl">Smart-Robe</span>
        <div>
          <h1 className="font-display text-5xl leading-[1.05] tracking-tight lg:text-6xl">
            Order fights chaos.
            <br />
            Wear what you own.
          </h1>
          <p className="mt-6 max-w-md text-paper/75">
            An AI stylist that learns your taste, builds outfits from your own wardrobe for today's weather and
            plans, and shows them on you before you get dressed.
          </p>
        </div>
        <ol className="grid gap-4 text-sm text-paper/80 sm:grid-cols-3">
          <li>
            <b className="block text-paper">1 · Understand style</b>CLIP reads every garment you photograph.
          </li>
          <li>
            <b className="block text-paper">2 · Know your taste</b>A style test, then learning from what you wear.
          </li>
          <li>
            <b className="block text-paper">3 · Show the result</b>Virtual try-on on your own photo.
          </li>
        </ol>
      </section>
      <section className="flex items-center p-10 lg:p-16">
        <div className="w-full max-w-sm space-y-10">
          <form onSubmit={create} className="space-y-4">
            <h2 className="font-display text-3xl">Start your wardrobe</h2>
            <input className="input" placeholder="Your name" value={name} onChange={(e) => setName(e.target.value)} required maxLength={80} />
            <button className="btn-primary w-full" disabled={busy || !name.trim()}>
              Create profile
            </button>
          </form>
          <form onSubmit={open} className="space-y-3 border-t border-line pt-8">
            <p className="label">Already have a profile?</p>
            <div className="flex gap-2">
              <input className="input" placeholder="Profile id" value={existing} onChange={(e) => setExisting(e.target.value)} />
              <button className="btn-ghost" disabled={!existing.trim()}>
                Open
              </button>
            </div>
          </form>
          {error && <ErrorNote>{error}</ErrorNote>}
        </div>
      </section>
    </div>
  )
}
