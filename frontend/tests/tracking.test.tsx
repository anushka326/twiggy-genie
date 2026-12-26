import { describe, it, expect, vi, afterEach } from 'vitest'
import { render, waitFor, act } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { Tracking } from '../src/Orders'
import { sessionKey } from '../src/api'
import type { Order } from '../src/types'

const orderId = '11111111-1111-1111-1111-111111111111'
const conversationId = '22222222-2222-2222-2222-222222222222'

const baseOrder: Order = {
  order_id: orderId,
  restaurant_id: 'R035',
  items: [
    {
      dish_id: 'D0851',
      name: 'Veg Hakka Noodles',
      quantity: 1,
      unit_price: 272,
      subtotal: 272,
      veg_type: 'veg',
      jain_friendly: false,
      allergens: ['gluten', 'soy'],
    },
  ],
  total: 272,
  status: 'PLACED',
  placed_at: '2026-12-26T00:00:00Z',
  updated_at: '2026-12-26T00:00:00Z',
  eta_minutes: 21,
  can_cancel: true,
  events: [{ status: 'PLACED', occurred_at: '2026-12-26T00:00:00Z' }],
}

function mount(initial?: Order) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  })
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter>
        <Tracking id={orderId} cid={conversationId} initial={initial} />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
  sessionStorage.clear()
})

describe('BUG-01 regression: Tracking SSE endpoint', () => {
  it('streams GET from the order-specific SSE path and updates status from order_status frames', async () => {
    sessionStorage.setItem(sessionKey, 'test-bearer')
    const accepted: Order = {
      ...baseOrder,
      status: 'ACCEPTED',
      events: [
        ...baseOrder.events,
        { status: 'ACCEPTED', occurred_at: '2026-12-26T00:00:30Z' },
      ],
    }
    const sse =
      `event: order_status\ndata: ${JSON.stringify({
        type: 'order_status',
        run_id: 'run-1',
        conversation_id: conversationId,
        sequence: 1,
        data: accepted,
      })}\n\n` +
      `event: done\ndata: ${JSON.stringify({
        type: 'done',
        run_id: 'run-1',
        conversation_id: conversationId,
        sequence: 2,
        data: { outcome: 'timeout' },
      })}\n\n`

    const fetcher = vi.fn(async (url: string) => {
      if (url.endsWith(`/orders/${orderId}/stream`)) {
        return new Response(sse, { headers: { 'Content-Type': 'text/event-stream' } })
      }
      return Response.json({ order: baseOrder })
    })
    vi.stubGlobal('fetch', fetcher)

    const { getByText } = mount(baseOrder)
    await waitFor(() => {
      expect(fetcher).toHaveBeenCalledWith(
        expect.stringContaining(`/api/chat/conversations/${conversationId}/orders/${orderId}/stream`),
        expect.objectContaining({
          method: 'GET',
          headers: expect.objectContaining({
            Accept: 'text/event-stream',
            Authorization: 'Bearer test-bearer',
          }),
        }),
      )
    })
    await waitFor(() => expect(getByText('Accepted')).toBeInTheDocument())
    expect(fetcher.mock.calls.some(([url]) => url.endsWith(`/api/chat/conversations/${conversationId}/stream`))).toBe(false)
  })

  it('starts 10-second REST polling fallback after SSE streaming fails', async () => {
    vi.useFakeTimers()
    sessionStorage.setItem(sessionKey, 'test-bearer')
    let restCalls = 0
    const accepted: Order = {
      ...baseOrder,
      status: 'ACCEPTED',
      events: [
        ...baseOrder.events,
        { status: 'ACCEPTED', occurred_at: '2026-12-26T00:00:30Z' },
      ],
    }
    const fetcher = vi.fn(async (url: string) => {
      if (url.endsWith(`/orders/${orderId}/stream`)) {
        return new Response('', { status: 503 })
      }
      if (url.endsWith(`/api/orders/${orderId}`)) {
        restCalls++
        return Response.json({ order: restCalls >= 2 ? accepted : baseOrder })
      }
      return Response.json({ order: baseOrder })
    })
    vi.stubGlobal('fetch', fetcher)

    const { container } = mount(baseOrder)
    // Flush initial mount SSE (503) and initial REST fetch (caused by initialDataUpdatedAt: 0).
    await act(async () => {
      await vi.advanceTimersByTimeAsync(0)
    })
    expect(fetcher).toHaveBeenCalledWith(
      expect.stringContaining(`/api/chat/conversations/${conversationId}/orders/${orderId}/stream`),
      expect.objectContaining({ method: 'GET' }),
    )
    expect(restCalls).toBe(1)
    expect(container.querySelector('.pill')?.textContent).toBe('Placed')

    // Before the 10-second interval elapses, no fallback poll should have fired.
    await act(async () => {
      await vi.advanceTimersByTimeAsync(9000)
    })
    expect(restCalls).toBe(1)

    // At >= 10 seconds, the fallback poll fires and updates the status pill.
    await act(async () => {
      await vi.advanceTimersByTimeAsync(1500)
    })
    expect(restCalls).toBe(2)
    expect(container.querySelector('.pill')?.textContent).toBe('Accepted')
  })
})
