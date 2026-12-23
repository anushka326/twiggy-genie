import { describe, it, expect, vi } from 'vitest'
import { api, explain, parseStream, safe, sessionKey, stream } from '../src/api'
import { currentPrompt, mergeRuns, toTurn } from '../src/ChatParts'
import type { Run, Frame, Prompt, Cart, History, Profile } from '../src/types'
const frame = (sequence: number, type: string, data: unknown) =>
  JSON.stringify({ type, run_id: 'run', conversation_id: 'conversation', sequence, data })
const payload =
  'event: assistant_delta\r\ndata: ' +
  frame(1, 'assistant_delta', { text: '₹250 🌿' }) +
  '\r\n\r\ndata: ' +
  frame(2, 'done', { outcome: 'answered' }) +
  '\n\n'
function body(text: string, bytes = false) {
  const buf = new TextEncoder().encode(text)
  return new ReadableStream<Uint8Array>({
    start(c) {
      if (bytes) for (const b of buf) c.enqueue(new Uint8Array([b]))
      else c.enqueue(buf)
      c.close()
    },
  })
}
describe('Authenticated streams', () => {
  it.each([true, false])(
    'decodes split UTF-8, CRLF and multiple frames per chunk (%s)',
    async (split) => {
      const events: Frame[] = []
      await parseStream(body(payload, split), (e) => events.push(e))
      expect(events.map((e) => e.type)).toEqual(['assistant_delta', 'done'])
      expect(events[0].data).toEqual({ text: '₹250 🌿' })
    },
  )
  it('accepts multiline data, ignores comments and duplicates', async () => {
    const receive = vi.fn(),
      one =
        ': hello\ndata: ' +
        frame(1, 'error', { code: 'RATE_LIMITED' }).replace(',"sequence"', ',\ndata: "sequence"') +
        '\n\n'
    await parseStream(body(one + one + 'data: ' + frame(2, 'done', {}) + '\n\n'), receive)
    expect(receive).toHaveBeenCalledTimes(2)
    expect(receive.mock.calls[0][0].type).toBe('error')
  })
  it('reports an interruption without done', async () => {
    await expect(parseStream(body(payload.split('data: ')[0]), vi.fn())).rejects.toThrow('Interrupted')
  })
  it('rejects missing events', async () => {
    await expect(parseStream(body('data: ' + frame(2, 'done', {}) + '\n\n'), vi.fn())).rejects.toThrow(
      'Missing',
    )
  })
  it('refuses frames from a previous conversation', async () => {
    const callback = vi.fn()
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => new Response(payload, { headers: { 'Content-Type': 'text/event-stream' } })),
    )
    await expect(stream('new', null, new AbortController().signal, callback)).rejects.toThrow(
      'Wrong chat',
    )
    expect(callback).not.toHaveBeenCalled()
  })
  it('sends bearer only in headers and expires the session on 401', async () => {
    sessionStorage.setItem(sessionKey, 'mock-session')
    const listener = vi.fn()
    window.addEventListener('session-end', listener, { once: true })
    const fetcher = vi.fn(async () =>
      Response.json({ error: { code: 'UNAUTHORIZED', message: 'Expired' } }, { status: 401 }),
    )
    vi.stubGlobal('fetch', fetcher)
    await expect(api('/api/me')).rejects.toThrow('Expired')
    expect(fetcher).toHaveBeenCalledWith(
      expect.not.stringContaining('mock-session'),
      expect.objectContaining({
        headers: expect.objectContaining({ Authorization: 'Bearer mock-session' }),
      }),
    )
    expect(listener).toHaveBeenCalledOnce()
  })
  it('does not retry an uncertain write', async () => {
    const f = vi.fn().mockRejectedValue(new TypeError())
    vi.stubGlobal('fetch', f)
    await expect(api('/api/cart/items', 'POST', {})).rejects.toThrow()
    expect(f).toHaveBeenCalledOnce()
  })
  it('explains server-provided totals', () => {
    expect(
      explain({
        code: 'BUDGET_EXCEEDED',
        message: '',
        retryable: false,
        details: { total: 686, budget: 500, difference: 186 },
      }),
    ).toContain('₹686 exceeds your ₹500 budget by ₹186')
  })
  it('removes common credential strings', () =>
    expect(safe('Bearer sample postgres://u:p@host confirmation_id=internal')).toBe(
      '[hidden] [hidden] [hidden]',
    ))
})
const expires_at = new Date(Date.now() + 240000).toISOString()
const prompt: Prompt = {
  prompt_id: 'first',
  source_event_id: 'evt',
  stage: 'AWAITING_APPROVAL',
  expires_at,
  total: 2000,
  profile_version: 2,
}
const cart = { version: 1, total: 2000 } as Cart
const profile = { version: 2 } as Profile
const run = {
  event_id: 'evt',
  sequence: 1,
  response: {
    events: [
      { type: 'order_preview', data: { cart } },
      { type: 'approval_required', data: prompt },
    ],
  },
} as Run
const h = { state: { stage: prompt.stage, prompt }, runs: [run] } as History
describe('Approval controls', () => {
  it('only attaches the public prompt ID to affirmative turns', () => {
    expect(toTurn('Yes, confirm this order', prompt, 'event')).toEqual({
      message: 'Yes, confirm this order',
      event_id: 'event',
      reply_to_prompt_id: 'first',
    })
    for (const m of ['Yes, but cheaper', 'No', 'What if I say yes?', 'yes, add one more'])
      expect(toTurn(m, prompt)).not.toHaveProperty('reply_to_prompt_id')
    expect(toTurn('yes')).not.toHaveProperty('reply_to_prompt_id')
  })
  it('requires the current saved prompt and cart', () => {
    expect(currentPrompt(h, cart, profile)).toBe(prompt)
    expect(currentPrompt(h, { ...cart, version: 3 }, profile)).toBeUndefined()
    expect(currentPrompt(h, cart, { ...profile, version: 3 })).toBeUndefined()
    expect(
      currentPrompt({ ...h, state: { ...h.state, stage: 'RUNNING' } }, cart, profile),
    ).toBeUndefined()
  })
  it('expires before submission', () => {
    expect(currentPrompt(h, cart, profile, Date.parse(expires_at))).toBeUndefined()
    expect(toTurn('Yes', { ...prompt, expires_at: new Date(0).toISOString() })).not.toHaveProperty(
      'reply_to_prompt_id',
    )
  })
  it('requires a separate public challenge and a new event', () => {
    const second: Prompt = {
      ...prompt,
      source_event_id: 'evt2',
      stage: 'AWAITING_ADDITIONAL_APPROVAL',
      prompt_id: 'second',
      total: 2100,
    }
    const highCart = { ...cart, total: 2100 }
    const runs = [
      { ...run, response: { events: [{ type: 'order_preview', data: { cart: highCart } }] } },
      {
        event_id: 'evt2',
        sequence: 2,
        response: { events: [{ type: 'additional_approval_required', data: second }] },
      },
    ] as Run[]
    const high = { ...h, runs, state: { stage: second.stage, prompt: second } }
    const next = currentPrompt(high, highCart, profile)
    expect(toTurn('Yes', next).reply_to_prompt_id).toBe('second')
    expect(toTurn('Yes', next).event_id).not.toBe(toTurn('Yes', prompt).event_id)
  })
  it('orders turns, deduplicating replays and transient rows', () => {
    const later = { ...run, event_id: 'next', sequence: 2 }
    expect(mergeRuns([later, run], later)).toEqual([run, later])
  })
})
