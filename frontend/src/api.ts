import type { Failure, Frame, Turn } from './types'
export const base = (
  import.meta.env.VITE_API_BASE_URL ||
  (import.meta.env.DEV ? 'http://127.0.0.1:8000' : window.location.origin)
).replace(/\/+$/, '')
export const chats = '/api/chat/conversations'
export const inr = (value: number) => '₹' + value.toLocaleString('en-IN')
export const safe = (s: string) =>
  s.replace(
    /bearer\s+\S+|(?:gsk_|sk-|eyJ)[\w.-]+|postgres(?:ql)?(?:\+psycopg)?:\/\/\S+|(?:password|jwt_secret|api_key|confirmation_id)\s*[:=]\s*\S+|[\w-]{40,}/gi,
    '[hidden]',
  )
export function explain(f: Failure) {
  const d = f.details
  if (f.code === 'BUDGET_EXCEEDED' && d?.total != null && d.budget != null && d.difference != null)
    return `${inr(d.total)} exceeds your ${inr(d.budget)} budget by ${inr(d.difference)}. Try fewer items.`
  const messages: Record<string, string> = {
    LOCATION_REQUIRED: 'Check your city and delivery coordinates in Preferences.',
    DIET_CONFLICT: 'This dish conflicts with your diet. Pick a different dish.',
    ALLERGEN_CONFLICT: 'This dish includes an excluded allergen. Choose another dish.',
    RESTAURANT_CLOSED: 'This restaurant is closed. Choose an open restaurant.',
    MIXED_RESTAURANTS:
      'Your cart already contains food from another restaurant. Review or clear it before switching.',
    INVALID_CONFIRMATION: 'This approval is no longer valid. Review your cart again.',
    PREVIEW_EXPIRED: 'This preview has expired. Request a fresh review.',
    PREVIEW_CHANGED: 'Your order changed. Review it again.',
    RATE_LIMITED: 'Too many requests. Please wait before trying again.',
    TEMPORARILY_UNAVAILABLE: 'The database is unavailable. Check your cart and orders before retrying.',
    CHAT_BUSY: 'This conversation is busy. Reload its history in a moment.',
  }
  return messages[f.code] || safe(f.message || 'Request failed. Please try again later.')
}
export class RequestError extends Error {
  constructor(
    public info: Failure,
    public status = 0,
  ) {
    super(explain(info))
  }
}
export const issue = (err: unknown) =>
  err instanceof RequestError
    ? err.message
    : 'Connection interrupted. Check your cart and order history before making another change.'
export const sessionKey = 'twiggy.member'
export const member = () => sessionStorage.getItem(sessionKey)
async function fetchData(
  path: string,
  method: string,
  body: unknown,
  signal: AbortSignal,
  stream = false,
) {
  const token = member()
  let response: Response
  try {
    response = await fetch(base + path, {
      method,
      signal,
      redirect: 'error',
      cache: 'no-store',
      credentials: 'omit',
      headers: {
        Accept: stream ? 'text/event-stream' : 'application/json',
        ...(token ? { Authorization: 'Bearer ' + token } : {}),
        ...(body !== undefined ? { 'Content-Type': 'application/json' } : {}),
      },
      body: body !== undefined ? JSON.stringify(body) : undefined,
    })
  } catch (e) {
    if (signal.aborted && signal.reason?.name === 'TimeoutError')
      throw new RequestError({
        code: 'TIMEOUT',
        message: 'The request timed out. Check your cart and orders before another change.',
        retryable: false,
      })
    throw e
  }
  if (!response.ok) {
    if (response.status === 401 && token && token === member())
      window.dispatchEvent(new Event('session-end'))
    const data = await response.json().catch(() => null)
    throw new RequestError(
      data?.error?.code
        ? data.error
        : {
            message: 'The server is unavailable. Try again later.',
            code: 'SERVICE_ERROR',
            retryable: false,
          },
      response.status,
    )
  }
  return response
}
export async function api<T>(
  path: string,
  method = 'GET',
  body?: unknown,
  signal?: AbortSignal,
  timeoutMs = 45000,
): Promise<T> {
  const deadline = AbortSignal.timeout(timeoutMs)
  const r = await fetchData(path, method, body, signal ? AbortSignal.any([signal, deadline]) : deadline)
  return r.json()
}
export async function parseStream(body: ReadableStream<Uint8Array>, receive: (frame: Frame) => void) {
  const reader = body.getReader(),
    decoder = new TextDecoder()
  let buffer = '',
    complete = false
  const seen = new Set<number>()
  let run = ''
  try {
    while (!complete) {
      const { done, value } = await reader.read()
      buffer += decoder.decode(value, { stream: !done })
      if (buffer.length > 2_000_000) throw new Error('Oversized event')
      let match
      while ((match = /\r?\n\r?\n|\r\r/.exec(buffer))) {
        const block = buffer.slice(0, match.index)
        buffer = buffer.slice(match.index + match[0].length)
        const lines = block.split(/\r\n?|\n/)
        const payload = lines
          .filter((l) => l.startsWith('data:'))
          .map((l) => l.slice(5).replace(/^ /, ''))
          .join('\n')
        if (!payload) continue
        const frame = JSON.parse(payload) as Frame
        if (
          !Number.isInteger(frame.sequence) ||
          !frame.run_id ||
          !frame.data ||
          (run && frame.run_id !== run)
        )
          throw new Error('Invalid stream')
        run = frame.run_id
        if (seen.has(frame.sequence)) continue
        if (frame.sequence !== seen.size + 1) throw new Error('Missing event')
        seen.add(frame.sequence)
        receive(frame)
        if (frame.type === 'done') {
          complete = true
          break
        }
      }
      if (done && !complete) throw new Error('Interrupted stream')
    }
  } finally {
    await reader.cancel().catch(() => {})
    reader.releaseLock()
  }
}
export async function stream(
  cid: string,
  turn: Turn | null,
  signal: AbortSignal,
  onEvent: (e: Frame) => void,
  orderId?: string,
) {
  const endpoint = chats + '/' + cid + (orderId ? '/orders/' + orderId + '/stream' : '/stream')
  const r = await fetchData(
    endpoint,
    turn ? 'POST' : 'GET',
    turn ?? undefined,
    AbortSignal.any([signal, AbortSignal.timeout(turn ? 150000 : 330000)]),
    true,
  )
  if (!r.body || !r.headers.get('content-type')?.includes('text/event-stream'))
    throw new Error('Missing stream')
  await parseStream(r.body, (e) => {
    if (e.conversation_id !== cid) throw new Error('Wrong chat')
    onEvent(e)
  })
}
