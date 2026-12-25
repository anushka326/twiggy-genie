import { useEffect, useState } from 'react'
import {
  Check,
  ChevronDown,
  AlertTriangle,
  LoaderCircle,
  Search,
  Utensils,
  ShoppingBag,
  ClipboardCheck,
  Truck,
  Ban,
  ShieldCheck,
  Timer,
} from 'lucide-react'
import {
  type Frame,
  type Trace,
  type Cart,
  type Profile,
  type Preview,
  type Prompt,
  type History,
  type Run,
  type Turn,
} from './types'
import { inr, safe } from './api'
import { Lines } from './Orders'
import { Modal, time } from './ui'
export const operations: Record<string, { text: string; icon: typeof Search }> = {
  search_restaurants: { text: 'Searching restaurants', icon: Search },
  get_menu: { text: 'Reading menu', icon: Utensils },
  view_cart: { text: 'Checking cart', icon: ShoppingBag },
  add_to_cart: { text: 'Updating cart', icon: ShoppingBag },
  preview_order: { text: 'Preparing order preview', icon: ClipboardCheck },
  place_order: { text: 'Checking approval', icon: ShieldCheck },
  track_order: { text: 'Tracking order', icon: Truck },
  cancel_order: { text: 'Cancelling order', icon: Ban },
}
function summary(obj?: Record<string, unknown>) {
  const fields = [
    'action',
    'quantity',
    'dish_id',
    'replace_dish_id',
    'restaurant_id',
    'sort',
    'limit',
    'max_total',
    'max_price',
    'max_eta_minutes',
    'min_spice',
    'max_spice',
    'min_rating',
    'total',
    'lines',
    'status',
    'state',
    'restaurants',
    'dishes',
  ]
  return Object.entries(obj || {})
    .filter(([k, v]) => fields.includes(k) && ['string', 'number'].includes(typeof v))
    .map(([k, v]) => k + ' = ' + safe(String(v)))
    .join(' · ')
}
export function traceRows(events: Frame[]) {
  const rows = new Map<number, Trace>()
  events.forEach((e) => {
    if (e.type === 'tool_started' || e.type === 'tool_completed' || e.type === 'tool_failed')
      rows.set(e.data.index, e.data)
  })
  return Array.from(rows.values())
}
export function Traces({ events }: { events: Frame[] }) {
  const rows = traceRows(events)
  if (!rows.length) return null
  return (
    <details className="traces">
      <summary>
        <span className="signal" /> {rows.length} MCP {rows.length === 1 ? 'call' : 'calls'}{' '}
        <span>{rows.map((t) => safe(t.tool)).join(' · ')}</span>
        <ChevronDown size={14} />
      </summary>
      {rows.map((t) => {
        const Icon = operations[t.tool]?.icon || Search
        return (
          <div className="trace" key={t.index}>
            <div className="flex gap-2 items-center flex-wrap">
              <Icon size={16} />
              <b>{safe(t.tool)}</b>
              {t.status === 'completed' ? (
                <Check size={15} />
              ) : t.status === 'started' ? (
                <LoaderCircle className="animate-spin" size={15} />
              ) : (
                <AlertTriangle size={15} />
              )}
              {t.status} {t.duration_ms != null && t.duration_ms + ' ms'}
            </div>
            <div>{summary(t.arguments)}</div>
            <div>{t.error_code ? safe(t.error_code) : summary(t.result)}</div>
          </div>
        )
      })}
    </details>
  )
}
export function toTurn(message: string, prompt?: Prompt, id: string = crypto.randomUUID()): Turn {
  const yes =
    /^(?:haan|han|haaan|हाँ|हां)(?:[, ]+confirm(?: kar do| karo)?)?[.!।]*$/i.test(message.trim()) ||
    /^(?:yes(?:,? (?:please|confirm(?: this order)?|place (?:it|the order)))?|confirm (?:this|my|the) order|i approve(?: this order)?|approve)[.!]*$/i.test(
      message.trim(),
    )
  return {
    message: message.trim(),
    event_id: id,
    ...(yes && prompt && Date.parse(prompt.expires_at) > Date.now()
      ? { reply_to_prompt_id: prompt.prompt_id }
      : {}),
  }
}
export function currentPrompt(
  h: History | undefined,
  cart: Cart | undefined,
  p?: Profile,
  now = Date.now(),
) {
  const a = h?.state.prompt
  if (
    !h ||
    !a ||
    !cart ||
    !p ||
    h.state.stage !== a.stage ||
    !h.runs.length ||
    !a.profile_version ||
    p.version !== a.profile_version ||
    !(Date.parse(a.expires_at) > now)
  )
    return
  const latest = h.runs.at(-1)!
  if (
    latest.event_id !== a.source_event_id ||
    !latest.response?.events.some(
      (e) =>
        (e.type === 'approval_required' || e.type === 'additional_approval_required') &&
        e.data.prompt_id === a.prompt_id,
    )
  )
    return
  const high = a.stage === 'AWAITING_ADDITIONAL_APPROVAL'
  const run = high ? h.runs.at(-2) : latest
  const event = run?.response?.events.find((e) => e.type === 'order_preview')
  if (
    event?.type !== 'order_preview' ||
    event.data.cart.version !== cart.version ||
    cart.total !== a.total ||
    event.data.cart.total !== a.total ||
    cart.blocked_by
  )
    return
  return a
}
export function mergeRuns(runs: Run[], live: Run | null) {
  return [...runs.filter((r) => r.event_id !== live?.event_id), ...(live ? [live] : [])].sort(
    (a, b) => a.sequence - b.sequence,
  )
}
export function PreviewCard({
  quote,
  profile,
  current = true,
}: {
  quote: Preview
  profile: Profile
  current?: boolean
}) {
  return (
    <article className="quote stack panel">
      <div className="row">
        <h3>Order preview</h3>
        <span className="pill">Simulation</span>
      </div>
      <b>{quote.restaurant.name}</b>
      <Lines items={quote.cart.items} />
      <div className="row total">
        Total <span>{inr(quote.cart.total)}</span>
      </div>
      <p>
        {quote.destination_summary} · {quote.cart.eta_minutes} min
        <br />
        {current && !profile.approximate_location && profile.address}
      </p>
      <small>
        <ShieldCheck size={15} /> Demo payment — no real money will be deducted.
      </small>
      <small>Simulated order and ETA. No food will be delivered.</small>
      {quote.requires_additional_confirmation && <b>Above ₹2,000 · Two separate approvals required</b>}
      <small>
        <Timer size={15} /> Expires {time(quote.expires_at)}
      </small>
    </article>
  )
}
export function Approval({
  prompt,
  send,
  edit,
}: {
  prompt: Prompt
  send: (text: string) => void
  edit: () => void
}) {
  const high = prompt.stage === 'AWAITING_ADDITIONAL_APPROVAL'
  const [show, setShow] = useState(high)
  const controls = (
    <div className="approval stack">
      <b>{high ? 'Second approval required' : 'Ready to confirm?'}</b>
      {high && (
        <p>
          This simulated order totals <strong>{inr(prompt.total)}</strong>, above ₹2,000. No order has
          been placed. Approve this amount again to proceed.
        </p>
      )}
      <div className="actions">
        <button className="btn" onClick={() => send('Yes, confirm this order')}>
          {high ? 'Approve ' + inr(prompt.total) + ' again' : 'Confirm order'}
        </button>
        <button className="outline" onClick={edit}>
          Edit cart
        </button>
        <button className="link" onClick={() => send('Cancel checkout')}>
          Cancel checkout
        </button>
      </div>
    </div>
  )
  return high ? (
    <>
      <button className="outline" onClick={() => setShow(true)}>
        Review high-value order · {inr(prompt.total)}
      </button>
      {show && (
        <Modal title="High-value order" close={() => setShow(false)}>
          {controls}
        </Modal>
      )}
    </>
  ) : (
    controls
  )
}
export function Progress({ events }: { events: Frame[] }) {
  const [s, set] = useState(0)
  useEffect(() => {
    const id = setInterval(() => set((t) => t + 1), 1000)
    return () => clearInterval(id)
  }, [])
  const active = traceRows(events).find((t) => t.status === 'started')
  return (
    <div className="progress" role="status">
      <LoaderCircle className="animate-spin" size={16} />
      {active ? operations[active.tool]?.text : 'Genie is working'} · {s}s
    </div>
  )
}
