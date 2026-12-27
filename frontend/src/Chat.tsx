import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useLocation, useNavigate, useParams } from 'react-router-dom'
import { useQueryClient, useQuery } from '@tanstack/react-query'
import {
  ArrowUp,
  MessageCircle,
  PanelLeft,
  Pencil,
  Plus,
  Leaf,
  Flame,
  Wallet,
  ShoppingBasket,
  MapPin,
  Truck,
  Salad,
  CodeXml,
  RefreshCw,
} from 'lucide-react'
import { api, chats, stream, safe, issue, inr, explain } from './api'
import { type Chat, type Run, type Frame, type History, type Prompt, type Turn } from './types'
import { useShop, useProfile, cartUrl, useGet } from './state'
import { CartPanel } from './Shell'
import { Modal, Loading, Notice, Problem, time } from './ui'
import { DishCard } from './Catalogue'
import { Tracking } from './Orders'
import { memoryUrl, type Memory } from './Memory'
import { useVoice } from './Voice'
import { mealSuggestion } from './meals'
import {
  Approval,
  currentPrompt,
  mergeRuns,
  PreviewCard,
  Progress,
  toTurn,
  Traces,
} from './ChatParts'
const suggestions = [
  { text: 'Show nearby restaurants.', icon: MapPin },
  { text: 'Find vegetarian food under ₹400.', icon: Leaf },
  { text: 'Something spicy within 30 minutes.', icon: Flame },
  { text: 'Show me Jain-friendly dinner options.', icon: Salad },
  { text: 'Find a budget-friendly meal for two.', icon: Wallet },
  { text: 'What is in my cart?', icon: ShoppingBasket },
  { text: 'Track my latest order.', icon: Truck },
]
function Sidebar({ cid, close }: { cid?: string; close: () => void }) {
  const navigate = useNavigate(),
    cache = useQueryClient(),
    [page, setPage] = useState(0)
  const { notify } = useShop()
  const list = useQuery({
    queryKey: ['chats', page],
    queryFn: ({ signal }) => api<Chat[]>(chats + '?offset=' + page * 20, 'GET', undefined, signal),
    staleTime: 0,
  })
  const [rename, setRename] = useState<Chat>(),
    [busy, setBusy] = useState(false)
  async function save(title?: string) {
    if (busy) return
    setBusy(true)
    try {
      const chat = await api<Chat>(
        chats + (rename ? '/' + rename.conversation_id : ''),
        rename ? 'PATCH' : 'POST',
        title ? { title } : {},
      )
      cache.invalidateQueries({ queryKey: ['chats'] })
      cache.invalidateQueries({ queryKey: ['history', chat.conversation_id] })
      setRename(undefined)
      setPage(0)
      close()
      navigate('/chat/' + chat.conversation_id)
    } catch (e) {
      notify(issue(e))
    } finally {
      setBusy(false)
    }
  }
  return (
    <div className="sidebar stack">
      <button className="outline" disabled={busy} onClick={() => save()}>
        <Plus size={18} /> New conversation
      </button>
      <span className="overline">Recent chats</span>
      {list.error ? (
        <Problem error={list.error} retry={list.refetch} />
      ) : list.isPending ? (
        <Loading />
      ) : !list.data?.length ? (
        <small>Your conversations will appear here.</small>
      ) : (
        list.data.map((c) => (
          <div
            className={'chat-link ' + (c.conversation_id === cid ? 'selected' : '')}
            key={c.conversation_id}
          >
            <Link to={'/chat/' + c.conversation_id} onClick={close}>
              <MessageCircle size={16} />
              <span>{c.title}</span>
            </Link>
            <button aria-label={'Rename ' + c.title} onClick={() => setRename(c)}>
              <Pencil size={14} />
            </button>
          </div>
        ))
      )}
      {rename && (
        <Modal title="Rename conversation" close={() => setRename(undefined)}>
          <form
            className="stack"
            onSubmit={(e) => {
              e.preventDefault()
              void save(String(new FormData(e.currentTarget).get('title')))
            }}
          >
            <label>
              Title
              <input name="title" required maxLength={90} defaultValue={rename.title} />
            </label>
            <button className="btn" disabled={busy}>
              Save title
            </button>
          </form>
        </Modal>
      )}
      {(page > 0 || list.data?.length === 20) && (
        <div className="row">
          <button className="link" disabled={!page} onClick={() => setPage(page - 1)}>
            Newer
          </button>
          <button
            className="link"
            disabled={list.data?.length !== 20}
            onClick={() => setPage(page + 1)}
          >
            Older
          </button>
        </div>
      )}
      <Link className="hub-link" to="/mcp">
        <CodeXml size={18} /> MCP developer hub
      </Link>
    </div>
  )
}
export default function Workspace() {
  const { cid } = useParams()
  const [side, show] = useState(false)
  return (
    <main className="workspace">
      <aside className="history">
        <Sidebar cid={cid} close={() => show(false)} />
      </aside>
      {side && (
        <Modal title="Conversations" side="left" close={() => show(false)}>
          <Sidebar cid={cid} close={() => show(false)} />
        </Modal>
      )}
      <Thread cid={cid} key={cid || 'new'} sidebar={() => show(true)} />
      <aside className="rail">
        <CartPanel />
      </aside>
    </main>
  )
}
function Thread({ cid, sidebar }: { cid?: string; sidebar: () => void }) {
  const location = useLocation(),
    navigate = useNavigate(),
    cache = useQueryClient()
  const { cart, open, busy: cartBusy } = useShop()
  const { data: tastes } = useGet<Memory>(memoryUrl)
  const provider = useGet<{ state: string; retry_after_seconds: number }>('/api/genie/status', 60000)
  const { data: profile } = useProfile(),
    health = useGet<{ status: string }>('/health', 60000)
  const [draft, setDraft] = useState(''),
    [busy, setBusy] = useState(false),
    [failure, setFailure] = useState(''),
    [live, setLive] = useState<Run | null>(null)
  const [older, setOlder] = useState<Run[]>([]),
    [paging, setPaging] = useState(false)
  const abort = useRef<AbortController | null>(null),
    locked = useRef(false),
    used = useRef('')
  const feed = useRef<HTMLDivElement>(null)
  const [now, setNow] = useState(() => Date.now())
  const voice = useVoice(draft, setDraft)
  const spokenRef = useRef('')
  const [meal, setMeal] = useState(() => mealSuggestion(new Date()))
  useEffect(() => {
    const timer = setInterval(() => setMeal(mealSuggestion(new Date())), 60000)
    return () => clearInterval(timer)
  }, [])
  const history = useQuery({
    queryKey: ['history', cid],
    queryFn: ({ signal }) => api<History>(chats + '/' + cid, 'GET', undefined, signal),
    enabled: !!cid && !busy,
    staleTime: 0,
    refetchInterval: (q) =>
      q.state.data?.state.stage === 'RUNNING' && q.state.dataUpdateCount < 18 ? 5000 : false,
  })
  const h = history.data
  const prompt = currentPrompt(h, cart, profile, now)
  const pending = !!h?.state.prompt
  useEffect(() => {
    if (!pending) return
    const timer = setInterval(() => setNow(Date.now()), 1000)
    return () => clearInterval(timer)
  }, [pending])
  useEffect(() => {
    if (cid) sessionStorage.setItem('lastChat', cid)
    else sessionStorage.removeItem('lastChat')
    return () => {
      abort.current?.abort()
    }
  }, [cid])
  const blocked =
    busy || cartBusy || (!!cid && (!h || h.state.stage === 'RUNNING' || !!history.error))
  const runs = mergeRuns([...older, ...(h?.runs || [])], live)
  const lastId = runs.at(-1)?.event_id
  const sendTurn = useCallback(
    async (turn: Turn) => {
      if (locked.current || !cid) return
      locked.current = true
      setBusy(true)
      setFailure('')
      const controller = new AbortController()
      abort.current = controller
      const events: Frame[] = []
      const run: Run = {
        event_id: turn.event_id,
        message: safe(turn.message),
        sequence: (h?.sequence || 0) + 1,
        run_id: '',
        created_at: new Date().toISOString(),
        response: null,
      }
      setLive(run)
      try {
        await stream(cid, turn, controller.signal, (e) => {
          if (controller.signal.aborted) return
          events.push(e)
          run.run_id = e.run_id
          if (e.type === 'cart') cache.setQueryData([cartUrl], { cart: e.data })
          if (e.type === 'order_placed' || e.type === 'order_status') {
            cache.setQueryData(['/api/orders/' + e.data.order_id], { order: e.data })
            cache.invalidateQueries({ queryKey: ['orders'] })
          }
          setLive({ ...run, response: { message: '', events: [...events], state: {} } })
        })
      } catch (e) {
        if (!controller.signal.aborted)
          setFailure(issue(e) + ' Reload saved history before another request.')
      } finally {
        if (!controller.signal.aborted) {
          cache.invalidateQueries({ queryKey: [cartUrl] })
          if (events.some((e) => e.type === 'error')) void provider.refetch()
          cache.invalidateQueries({ queryKey: [memoryUrl] })
          cache.invalidateQueries({ queryKey: ['chats'] })
          const result = await history.refetch()
          if (!controller.signal.aborted) {
            if (result.data?.runs.some((r) => r.event_id === turn.event_id)) setLive(null)
            else
              setFailure(
                'Delivery uncertain. Reload history and check the cart and orders before making changes.',
              )
            setNow(Date.now())
            setBusy(false)
            locked.current = false
          }
        }
      }
    },
    [cid, cache, h?.sequence, history, provider],
  )
  function send(message: string, current?: Prompt) {
    if (!message.trim() || blocked || locked.current || voice.listening) return
    const turn = toTurn(message, current)
    setDraft('')
    if (cid) void sendTurn(turn)
    else {
      locked.current = true
      setBusy(true)
      setFailure('')
      api<Chat>(chats, 'POST', { title: message.trim().slice(0, 65) })
        .then((c) => {
          cache.invalidateQueries({ queryKey: ['chats'] })
          navigate('/chat/' + c.conversation_id, { replace: true, state: { turn } })
        })
        .catch((e) => {
          setFailure(issue(e))
          setDraft(message)
          locked.current = false
          setBusy(false)
        })
    }
  }
  // Navigation carries a new request only. Never forward consent through a redirect.
  const intent = location.state as { turn?: Turn; review?: string } | null
  useEffect(() => {
    if (!cid || !intent || blocked || used.current === location.key) return
    const turn = intent.review ? toTurn('Place my order', undefined, intent.review) : intent.turn
    if (!turn || turn.reply_to_prompt_id) return
    used.current = location.key
    navigate(location.pathname, { replace: true, state: null })
    if (!h?.runs.some((r) => r.event_id === turn.event_id)) void sendTurn(turn)
  }, [blocked, cid, location.key, location.pathname, intent, navigate, sendTurn, h])
  useEffect(() => {
    if (feed.current) feed.current.scrollTop = feed.current.scrollHeight
  }, [lastId, live?.response?.events.length, prompt?.prompt_id, h?.sequence])
  useEffect(() => {
    const latest = h?.runs.at(-1)
    if (!voice.autoSpeak) {
      if (latest?.run_id) spokenRef.current = latest.run_id
      return
    }
    if (!busy && latest?.run_id && latest.response?.message && spokenRef.current !== latest.run_id) {
      spokenRef.current = latest.run_id
      voice.speak(latest.run_id, latest.response.message)
    }
  }, [busy, h?.runs, voice.autoSpeak]) // eslint-disable-line react-hooks/exhaustive-deps
  async function loadOlder() {
    if (!cid || !runs[0]) return
    setPaging(true)
    try {
      const more = await api<History>(chats + '/' + cid + '?before=' + runs[0].sequence)
      setOlder((prev) => [...more.runs, ...prev])
    } catch (e) {
      setFailure(issue(e))
    } finally {
      setPaging(false)
    }
  }
  const retry = async () => {
    if (cid) {
      const result = await history.refetch()
      if (result.isSuccess) {
        setLive(null)
        setFailure('')
        cache.invalidateQueries({ queryKey: [cartUrl] })
      }
    } else setFailure('')
  }
  return (
    <section className="thread">
      <div className="thread-top row">
        <div className="flex gap-2 items-center min-w-0">
          <button className="icon small-nav" aria-label="Show conversations" onClick={sidebar}>
            <PanelLeft size={19} />
          </button>
          <h2>{h?.title || 'New conversation'}</h2>
        </div>
        <span className="flex items-center gap-2">
          <small className={health.data?.status === 'ok' && !health.error ? 'online' : ''}>
            {health.error ? 'Offline' : health.data ? 'API online' : 'Connecting'}
          </small>
          {cid && (
            <button
              className="icon"
              aria-label="Reload conversation"
              onClick={retry}
              disabled={busy}
            >
              <RefreshCw size={15} />
            </button>
          )}
        </span>
      </div>
      <div ref={feed} className="feed">
        <div className="messages">
          {cid && history.isPending ? (
            <Loading label="Loading conversation…" />
          ) : history.error ? (
            <Problem error={history.error} retry={retry} />
          ) : !runs.length && !busy ? (
            <div className="greeting">
              <img src="/genie.svg" alt="" />
              <h1>
                Hi! I'm Genie.
                <br />
                What are you <em>craving</em> today?
              </h1>
              <p>Tell me your preferences or pick a starting point.</p>
              <div className="suggestions">
                <button onClick={() => send(meal)} disabled={blocked || voice.listening}>
                  <Salad size={18} /> {meal}
                </button>
                {tastes?.enabled && (tastes.cuisine || tastes.spice || tastes.inferred.length > 0) && (
                  <button onClick={() => send(tastes.inferred.length ? 'Show my usual' : 'Recommend based on my preferences')}
                    disabled={blocked}>
                    <Salad size={18} /> {tastes.inferred.length ? 'Show my usual' : 'Use my saved tastes'}
                  </button>
                )}
                {suggestions.map(({ text, icon: Icon }) => (
                  <button key={text} onClick={() => send(text)} disabled={blocked}>
                    <Icon size={18} />
                    {text}
                  </button>
                ))}
              </div>
            </div>
          ) : null}
          {runs[0]?.sequence > 1 && (
            <button className="link" disabled={paging} onClick={loadOlder}>
              Load earlier messages
            </button>
          )}
          {runs.map((r, index) => {
            const events = r.response?.events || []
            const last = index === runs.length - 1
            const streaming = last && busy
            const txt = events
              .flatMap((e) => (e.type === 'assistant_delta' ? [e.data.text] : []))
              .join('')
            const err = events.find((e) => e.type === 'error')
            return (
              <section className="exchange" key={r.event_id}>
                <div className="user">
                  <div>{safe(r.message)}</div>
                  <small>{time(r.created_at)}</small>
                </div>
                <div className="assistant">
                  <div className="by">
                    <img src="/genie.svg" alt="" /> Genie
                    {!streaming && txt && voice.speaker(r.event_id, txt)}
                  </div>
                  <Traces events={events} />
                  {last && profile && events.some((e) => e.type === 'recommendation' &&
                    e.data.profile_version !== profile.version) && (
                    <button className="outline" disabled={blocked || voice.listening}
                      onClick={() => send('Show nearby restaurants.')}>
                      <MapPin size={16} /> Refresh nearby suggestions
                    </button>
                  )}
                  {txt && (
                    <div className="bubble" aria-live={streaming ? 'polite' : 'off'}>
                      {safe(txt)}
                    </div>
                  )}
                  {events.map((e) => {
                    if (e.type === 'recommendation')
                      return (
                        <DishCard
                          key={e.sequence}
                          category={e.data.cuisine}
                          profileVersion={profile?.version}
                          dish={e.data}
                          send={send}
                          disabled={blocked}
                        />
                      )
                    if (e.type === 'cart')
                      return <small key={e.sequence}>Cart at this turn · {inr(e.data.total)}</small>
                    if (e.type === 'order_preview' && profile)
                      return (
                        <PreviewCard
                          current={!!prompt && prompt.expires_at === e.data.expires_at}
                          key={e.sequence}
                          quote={e.data}
                          profile={profile}
                        />
                      )
                    if (e.type === 'order_placed' || e.type === 'order_status')
                      return last && cid && !busy ? (
                        <Tracking
                          key={e.sequence}
                          id={e.data.order_id}
                          cid={cid}
                          initial={e.data}
                        />
                      ) : (
                        <Link key={e.sequence} className="link" to={'/orders/' + e.data.order_id}>
                          View order →
                        </Link>
                      )
                    return null
                  })}
                  {err?.type === 'error' && (
                    <Notice>
                      {explain(err.data)}{' '}
                      {err.data.retryable && err.data.retry_after_seconds
                        ? 'Wait ' + err.data.retry_after_seconds + ' seconds.'
                        : ''}
                    </Notice>
                  )}
                  {streaming ? (
                    <Progress events={events} />
                  ) : !r.response ? (
                    <small>Waiting for saved results. Reload history before retrying.</small>
                  ) : null}
                  {last &&
                    !blocked &&
                    pending &&
                    (prompt ? (
                      <Approval
                        key={prompt.prompt_id}
                        prompt={prompt}
                        send={(m) => send(m, prompt)}
                        edit={() => {
                          send('Cancel checkout')
                          open()
                        }}
                      />
                    ) : (
                      <Notice>
                        Preview expired or changed. Refresh your cart and review again.
                      </Notice>
                    ))}
                </div>
              </section>
            )
          })}
          {failure && (
            <Notice>
              {failure}{' '}
              <button className="link" onClick={retry}>
                Reload saved state
              </button>
            </Notice>
          )}
        </div>
      </div>
      <div className="composer-wrap">
        {voice.notice && <p role="status" className="voice-notice">{voice.notice}</p>}
        {provider.data && provider.data.state !== 'available' && (
          <p role="status" className="provider-status">
            Genie is temporarily busy. {provider.data.retry_after_seconds > 0 &&
              'Try in about ' + Math.ceil(provider.data.retry_after_seconds / 60) + ' min. '}
            <Link className="link" to="/discover">Browse restaurants</Link> or review your cart.
          </p>
        )}
        <form
          className="composer"
          onSubmit={(e) => {
            e.preventDefault()
            send(draft, prompt)
          }}
        >
          <textarea
            aria-label="Message Genie"
            readOnly={voice.listening}
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            rows={1}
            placeholder="Ask Genie about food, your cart or an order…"
            maxLength={1800}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
                e.preventDefault()
                e.currentTarget.form?.requestSubmit()
              }
            }}
          />
          {voice.controls(blocked)}
          <button className="btn" aria-label="Send message" disabled={blocked || voice.listening || !draft.trim()}>
            <ArrowUp size={21} />
          </button>
        </form>
        <small aria-live="polite">
          {busy ? 'Waiting for Genie…' : 'Simulated orders · Your browser may process speech online'}
        </small>
      </div>
    </section>
  )
}
