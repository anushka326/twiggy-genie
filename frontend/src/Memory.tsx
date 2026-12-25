import { useState } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { Brain, Trash2 } from 'lucide-react'
import { api, issue, safe } from './api'
import { useGet } from './state'
import { Loading, Notice, Problem } from './ui'

export const memoryUrl = '/api/me/memory'
export type Memory = {
  enabled: boolean
  cuisine: string | null
  spice: string | null
  inferred: { name: string; dish_id: string; count: number }[]
}
const cuisines = [
  'South Indian', 'North Indian', 'Chinese', 'Biryani',
  'Street Food', 'Healthy', 'Desserts', 'Seafood',
]

export function GenieMemory() {
  const cache = useQueryClient()
  const memory = useGet<Memory>(memoryUrl)
  const [saving, setSaving] = useState(false)
  const [clear, setClear] = useState(false)
  const [problem, setProblem] = useState('')
  const [saved, setSaved] = useState('')
  const data = memory.data
  async function change(patch?: Partial<Pick<Memory, 'spice' | 'cuisine' | 'enabled'>>) {
    if (saving) return
    setSaving(true)
    setProblem('')
    setSaved('')
    try {
      await cache.cancelQueries({ queryKey: [memoryUrl] })
      const updated = await api<Memory>(memoryUrl, patch ? 'PATCH' : 'DELETE', patch)
      cache.setQueryData([memoryUrl], updated)
      setSaved(patch ? 'Genie Memory updated.' : 'Memory cleared. Your orders are still available.')
      setClear(false)
    } catch (e) {
      setProblem(issue(e))
    } finally {
      setSaving(false)
    }
  }
  return (
    <section className="genie-memory stack" aria-labelledby="memory-title">
      <h2 id="memory-title" className="flex items-center gap-2"><Brain size={21} /> Genie Memory</h2>
      <p className="muted">Use your tastes across chats. Your diet, allergies and budget always apply.</p>
      {!data ? memory.error ? <Problem error={memory.error} retry={memory.refetch} /> : <Loading /> : (
        <>
          <label className="flex items-center gap-2">
            <input type="checkbox" disabled={saving} checked={data.enabled}
              onChange={(e) => void change({ enabled: e.target.checked })} />
            Personalize my suggestions
          </label>
          <small>Turning this off pauses saved tastes and resets learning from orders.</small>
          <fieldset disabled={saving || !data.enabled} className="stack">
            <legend className="overline">Saved by you</legend>
            <div className="grid gap-3 sm:grid-cols-2">
              <label>Favourite cuisine
                <select value={data.cuisine || ''} onChange={(e) => void change({ cuisine: e.target.value || null })}>
                  <option value="">No preference</option>
                  {cuisines.map((c) => <option key={c}>{c}</option>)}
                </select>
              </label>
              <label>Preferred spice
                <select value={data.spice || ''} onChange={(e) => void change({ spice: e.target.value || null })}>
                  <option value="">No preference</option>
                  <option value="mild">Mild</option><option value="medium">Medium</option>
                  <option value="spicy">Spicy</option>
                </select>
              </label>
            </div>
          </fieldset>
          {data.enabled && <>
            <span className="overline">Inferred from your orders</span>
            {data.inferred.length ? <ol>{data.inferred.slice(0, 5).map((dish) =>
              <li className="flex justify-between gap-2 py-1" key={dish.dish_id}>
                <span>{safe(dish.name)} · {dish.dish_id}</span>
                <small>{dish.count} {dish.count === 1 ? 'order' : 'orders'}</small>
              </li>)}</ol> : <p>No learned dishes yet. Cancelled orders don’t count.</p>}
          </>}
          <small>Clearing removes saved tastes and stops using past orders. Your order history stays intact.</small>
          <div className="flex items-center gap-3 flex-wrap">
            {clear ? <>
              <button className="btn" disabled={saving} onClick={() => void change()}>Yes, clear memory</button>
              <button className="link" disabled={saving} onClick={() => setClear(false)}>Keep memory</button>
            </> : <button disabled={saving} onClick={() => setClear(true)} className="outline">
              <Trash2 size={15} /> Clear memory
            </button>}
            <span role="status">{saving ? 'Saving…' : saved}</span>
          </div>
          {problem && <Notice>{problem}</Notice>}
        </>
      )}
    </section>
  )
}
