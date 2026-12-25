import { useEffect, useState } from 'react'
import { useQueryClient, useQuery } from '@tanstack/react-query'
import { Link, useParams, useSearchParams } from 'react-router-dom'
import { Check, ArrowRight } from 'lucide-react'
import { api, inr, issue, stream } from './api'
import { useVenue } from './state'
import { Food, Loading, Modal, Notice, Problem, time } from './ui'
import { statuses, type Status, type Order, type Line } from './types'
export const terminal = (s: Status) => s === 'DELIVERED' || s === 'CANCELLED'
export function Lines({ items }: { items: Line[] }) {
  return (
    <div>
      {items.map((i) => (
        <div className="row py-2 item-line" key={i.dish_id}>
          <Food item={i} className="thumb" />
          <span>
            {i.quantity} × {i.name} <small>· {inr(i.unit_price)} each</small>
          </span>
          <strong>{inr(i.subtotal)}</strong>
        </div>
      ))}
    </div>
  )
}
export function Timeline({ order }: { order: Order }) {
  return (
    <ol className="timeline">
      {(Object.keys(statuses) as Status[])
        .filter((s) =>
          order.status === 'CANCELLED'
            ? order.events.some((e) => e.status === s)
            : s !== 'CANCELLED',
        )
        .map((s) => {
          const actual = order.events.find((e) => e.status === s)
          return (
            <li key={s} className={actual ? 'reached' : ''}>
              <i>{actual && <Check size={13} />}</i>
              {statuses[s]}{' '}
              {actual && <time dateTime={actual.occurred_at}>{time(actual.occurred_at)}</time>}
            </li>
          )
        })}
    </ol>
  )
}
const path = '/api/orders'
export function Tracking({ id, cid, initial }: { id: string; cid?: string; initial?: Order }) {
  const [confirm, setConfirm] = useState(false),
    [error, setError] = useState(''),
    [busy, setBusy] = useState(false),
    [fallback, setFallback] = useState(!cid)
  const cache = useQueryClient(),
    key = path + '/' + id
  const tracking = useQuery({
    queryKey: [key],
    queryFn: ({ signal }) => api<{ order: Order }>(key, 'GET', undefined, signal),
    initialData: initial ? { order: initial } : undefined,
    initialDataUpdatedAt: 0,
    refetchInterval: (q) =>
      fallback &&
      !q.state.error &&
      q.state.data &&
      !terminal(q.state.data.order.status) &&
      q.state.dataUpdateCount < 24
        ? 10000
        : false,
  })
  const o = tracking.data?.order
  const venue = useVenue(o?.restaurant_id)
  const finished = o && terminal(o.status)
  useEffect(() => {
    if (!cid || finished) return
    const controller = new AbortController()
    void stream(
      cid,
      null,
      controller.signal,
      (event) => {
        if (event.type === 'order_status' && event.data.order_id === id) {
          cache.setQueryData([key], { order: event.data })
          if (terminal(event.data.status)) cache.invalidateQueries({ queryKey: ['orders'] })
        }
      },
      id,
    )
      .catch(() => {})
      .finally(() => {
        if (!controller.signal.aborted) setFallback(true)
      })
    return () => controller.abort()
  }, [cid, id, key, finished, cache])
  async function cancel() {
    if (busy) return
    setBusy(true)
    setError('')
    try {
      const updated = await api<{ order: Order }>(key + '/cancel', 'POST')
      await cache.cancelQueries({ queryKey: [key] })
      cache.setQueryData([key], updated)
      cache.invalidateQueries({ queryKey: ['orders'] })
    } catch (e) {
      setError(issue(e))
      tracking.refetch()
    } finally {
      setBusy(false)
      setConfirm(false)
    }
  }
  if (!o)
    return tracking.error ? (
      <Problem error={tracking.error} retry={tracking.refetch} />
    ) : (
      <Loading />
    )
  return (
    <article className="tracking panel stack">
      <div className="row">
        <h2>{venue?.name || o.restaurant_id}</h2>
        <span className="pill">{statuses[o.status]}</span>
      </div>
      <small>Simulated order · {id}</small>
      <small>Tracking is simulated. No food will be delivered and no money will be charged.</small>
      <div className="row">
        <span>
          {new Date(o.placed_at).toLocaleDateString('en-IN')} · {time(o.placed_at)}
        </span>
        ETA {o.eta_minutes} min
      </div>
      <Lines items={o.items} />
      <div className="row total">Total {inr(o.total)}</div>
      <Timeline order={o} />
      {tracking.error && <Problem error={tracking.error} retry={tracking.refetch} />}
      {error && <Notice>{error}</Notice>}
      <div className="flex flex-wrap gap-4">
        {cid && (
          <Link className="link" to={'/orders/' + id}>
            Track order <ArrowRight size={16} />
          </Link>
        )}
        {!finished && (
          <button className="link" onClick={() => tracking.refetch()}>
            Refresh status
          </button>
        )}
        {o.can_cancel && (
          <button className="link danger" onClick={() => setConfirm(true)}>
            Cancel order
          </button>
        )}
      </div>
      {confirm && (
        <Modal close={() => setConfirm(false)} title="Cancel this order?">
          <p>
            {venue?.name || o.restaurant_id} · {inr(o.total)}
          </p>
          <div className="row">
            <button className="outline" onClick={() => setConfirm(false)}>
              Keep order
            </button>
            <button className="btn" disabled={busy || !o.can_cancel} onClick={cancel}>
              Yes, cancel order
            </button>
          </div>
        </Modal>
      )}
    </article>
  )
}
function Summary({ order: o }: { order: Order }) {
  const venue = useVenue(o.restaurant_id)
  return (
    <Link className="panel stack" to={'/orders/' + o.order_id}>
      <div className="row">
        <h3>{venue?.name || o.restaurant_id}</h3>
        <span className="pill">{statuses[o.status]}</span>
      </div>
      <small>
        {new Date(o.placed_at).toLocaleString('en-IN')} · {o.order_id}
      </small>
      <Lines items={o.items} />
      <div className="row">
        <b>{inr(o.total)}</b>
        <span className="link">
          {terminal(o.status) ? 'View details' : 'Track order'} <ArrowRight size={16} />
        </span>
      </div>
    </Link>
  )
}
function History() {
  const [params, set] = useSearchParams(),
    page = Number(params.get('page') || 0)
  const [status, filter] = useState('')
  const q = useQuery({
    queryKey: ['orders', page],
    queryFn: ({ signal }) =>
      api<{ orders: Order[] }>(path + '?limit=10&offset=' + page * 10, 'GET', undefined, signal),
    staleTime: 0,
  })
  const list = q.data?.orders.filter((o) => !status || o.status === status)
  return (
    <>
      <div className="row">
        <h1>Your orders</h1>
        <select
          aria-label="Filter this page by status"
          value={status}
          onChange={(e) => filter(e.target.value)}
        >
          <option value="">All on this page</option>
          {Object.entries(statuses).map(([k, v]) => (
            <option value={k} key={k}>
              {v}
            </option>
          ))}
        </select>
      </div>
      {q.isPending ? (
        <Loading />
      ) : q.error ? (
        <Problem error={q.error} retry={q.refetch} />
      ) : list?.length ? (
        list.map((o) => <Summary key={o.order_id} order={o} />)
      ) : (
        <div className="empty">
          {status || page ? 'No matching orders on this page.' : 'No orders yet.'}{' '}
          <Link to="/chat" className="link">
            Ask Genie
          </Link>
        </div>
      )}
      <div className="row">
        <button
          disabled={page === 0}
          onClick={() => set({ page: String(page - 1) })}
          className="outline"
        >
          Previous
        </button>
        <button
          disabled={q.data?.orders.length !== 10}
          onClick={() => set({ page: String(page + 1) })}
          className="outline"
        >
          Next
        </button>
      </div>
    </>
  )
}
export default function Orders() {
  const { orderId } = useParams()
  return (
    <main className="orders stack">
      {orderId ? (
        <>
          <Link to="/orders" className="link">
            ← All orders
          </Link>
          <h1>Order tracking</h1>
          <Tracking key={orderId} id={orderId} />
        </>
      ) : (
        <History />
      )}
    </main>
  )
}
