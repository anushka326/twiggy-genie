import { it, expect, vi } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { QueryClientProvider, QueryClient } from '@tanstack/react-query'
import { App } from '../src/main'
import Account from '../src/Account'
import { Approval, PreviewCard, Traces } from '../src/ChatParts'
import { Budget, CartPanel } from '../src/Shell'
import { ShopContext, type Shop, cartUrl, profileUrl } from '../src/state'
import { DishCard } from '../src/Catalogue'
import { terminal, Timeline } from '../src/Orders'
import type { Frame, Cart, Profile, Card, Prompt, Preview, Order } from '../src/types'
const dish: Card = {
  id: 'D0001',
  restaurant_id: 'R001',
  name: 'Mysore Masala Dosa',
  restaurant: 'Chaat Hub 1',
  cuisine: 'South Indian',
  veg_type: 'veg',
  jain_friendly: false,
  allergens: [],
  price: 343,
  rating: 4.1,
  spice_level: 4,
  eta_minutes: 37,
}
const cart = {
  restaurant_id: null,
  eta_minutes: 37,
  blocked_by: null,
  total: 686,
  subtotal: 686,
  version: 3,
  limits: { max_total: 800 },
  items: [{ ...dish, dish_id: dish.id, quantity: 2, unit_price: 343, subtotal: 686 }],
} as Cart
const profile = { address: 'Test destination', version: 2, budget: 1500 } as Profile
const quote = {
  cart,
  restaurant: { name: dish.restaurant },
  expires_at: '2032-01-01T10:00:00Z',
  destination_summary: 'Saved delivery address',
} as Preview
const prompt: Prompt = {
  prompt_id: 'test',
  stage: 'AWAITING_APPROVAL',
  source_event_id: 'turn',
  total: 686,
  expires_at: quote.expires_at,
}
it('protects private pages without an evaluator shortcut', async () => {
  render(
    <MemoryRouter initialEntries={['/orders']}>
      <App />
    </MemoryRouter>,
  )
  expect(await screen.findByText('Welcome back')).toBeInTheDocument()
})
it('validates signup and allows a password visibility change', () => {
  render(
    <MemoryRouter>
      <Account mode="signup" />
    </MemoryRouter>,
  )
  expect(screen.getByLabelText('Email address')).toBeInvalid()
  const field = screen.getByPlaceholderText('At least 8 characters')
  expect(field).toHaveAttribute('minlength', '8')
  fireEvent.click(screen.getByLabelText('Show password'))
  expect(field).toHaveAttribute('type', 'text')
})
it('reports sign in failure without storing credentials', async () => {
  vi.stubGlobal(
    'fetch',
    vi.fn(async () =>
      Response.json(
        { error: { code: 'UNAUTHORIZED', message: 'Invalid credentials' } },
        { status: 401 },
      ),
    ),
  )
  const signedIn = vi.fn()
  render(
    <MemoryRouter>
      <Account mode="login" signedIn={signedIn} />
    </MemoryRouter>,
  )
  fireEvent.change(screen.getByLabelText('Email address'), { target: { value: 'tester@example.org' } })
  fireEvent.change(screen.getByPlaceholderText('Your password'), { target: { value: 'test-only' } })
  fireEvent.click(screen.getByRole('button', { name: 'Log in' }))
  expect(await screen.findByRole('alert')).toHaveTextContent('Invalid credentials')
  expect(signedIn).not.toHaveBeenCalled()
})
it('shows prominent Sign up and Log in tabs with Sign up first and trims email on submit', async () => {
  const calls: { url: string; body: string }[] = []
  vi.stubGlobal(
    'fetch',
    vi.fn(async (url: string, init?: RequestInit) => {
      calls.push({ url, body: String(init?.body || '') })
      return Response.json({ access_token: 'tok-test' }, { status: 200 })
    }),
  )
  const signedIn = vi.fn()
  render(
    <MemoryRouter initialEntries={['/login']}>
      <Account mode="login" signedIn={signedIn} />
    </MemoryRouter>,
  )
  const nav = screen.getByRole('navigation', { name: 'Account mode' })
  const links = nav.querySelectorAll('a')
  expect(links).toHaveLength(2)
  expect(links[0]).toHaveTextContent('Sign up')
  expect(links[0]).toHaveAttribute('href', '/signup')
  expect(links[1]).toHaveTextContent('Log in')
  expect(links[1]).toHaveAttribute('href', '/login')
  expect(links[1]).toHaveAttribute('aria-current', 'page')
  fireEvent.change(screen.getByLabelText('Email address'), { target: { value: '  user@example.com  ' } })
  fireEvent.change(screen.getByPlaceholderText('Your password'), { target: { value: 'Pass!1234' } })
  fireEvent.click(screen.getByRole('button', { name: 'Log in' }))
  await vi.waitFor(() => expect(signedIn).toHaveBeenCalledWith('tok-test'))
  expect(JSON.parse(calls[0].body).email).toBe('user@example.com')
})
it('renders the actual recommendation and dispatches a chat edit with the ID', () => {
  const send = vi.fn()
  render(
    <MemoryRouter>
      <ShopContext.Provider value={{ busy: false } as Shop}>
        <DishCard dish={dish} send={send} category={dish.cuisine} />
      </ShopContext.Provider>
    </MemoryRouter>,
  )
  expect(screen.getByText('₹343')).toBeVisible()
  fireEvent.click(screen.getByRole('button', { name: /Add Mysore/ }))
  expect(send).toHaveBeenCalledWith('Add D0001')
})
it('hides the previous delivery estimate after a profile update', () => {
  const item = { ...dish, city: 'Bengaluru', distance_km: 0.85, profile_version: 3 }
  const draw = (version: number) => (
    <MemoryRouter>
      <ShopContext.Provider value={{ busy: false } as Shop}>
        <DishCard dish={item} category={dish.cuisine} profileVersion={version} />
      </ShopContext.Provider>
    </MemoryRouter>
  )
  const view = render(draw(3))
  expect(screen.getByText('850 m away')).toBeVisible()
  expect(screen.getByText('37 min')).toBeVisible()
  view.rerender(draw(4))
  expect(screen.queryByText('850 m away')).toBeNull()
  expect(screen.queryByText('37 min')).toBeNull()
  expect(screen.getByText(/Open the menu for current estimates/)).toBeVisible()
})
it('handles image fallback and escapes untrusted menu text', () => {
  const { container } = render(
    <MemoryRouter>
      <ShopContext.Provider value={{ busy: false } as Shop}>
        <DishCard dish={{ ...dish, name: '<script>doBadThings()</script>' }} category="South Indian" />
      </ShopContext.Provider>
    </MemoryRouter>,
  )
  expect(container.querySelector('script')).toBeNull()
  const image = container.querySelector('img')!
  fireEvent.error(image)
  expect(image).toHaveAttribute('src', '/genie.svg')
})
it('applies the tighter whole-cart budget', () => {
  render(<Budget cart={cart} budget={1500} />)
  expect(screen.getByText('₹114 left')).toBeVisible()
  expect(screen.getByRole('progressbar')).toHaveAttribute('max', '800')
})
it('waits for a confirmed new cart instead of showing an optimistic quantity', async () => {
  const cache = new QueryClient({ defaultOptions: { queries: { staleTime: Infinity } } })
  cache.setQueryData([profileUrl], profile)
  cache.setQueryData([cartUrl], { cart })
  const edit = vi.fn()
  function draw(current: Cart) {
    return (
      <QueryClientProvider client={cache}>
        <MemoryRouter>
          <ShopContext.Provider value={{ cart: current, edit } as unknown as Shop}>
            <CartPanel />
          </ShopContext.Provider>
        </MemoryRouter>
      </QueryClientProvider>
    )
  }
  const view = render(draw(cart))
  fireEvent.click(screen.getByLabelText('Decrease Mysore Masala Dosa'))
  expect(edit).toHaveBeenCalledWith({ action: 'set', dish_id: 'D0001', quantity: 1 })
  expect(screen.getByText('2')).toBeVisible()
  view.rerender(draw({ ...cart, items: [{ ...cart.items[0], quantity: 1 }], total: 343 }))
  await waitFor(() => expect(screen.getByText('1')).toBeVisible())
  expect(screen.getByText('₹457 left')).toBeVisible()
})
it('shows the preview and waits for a deliberate first decision', () => {
  const send = vi.fn()
  render(
    <>
      <PreviewCard quote={quote} profile={profile} />
      <Approval prompt={prompt} edit={vi.fn()} send={send} />
    </>,
  )
  expect(screen.getByText('Test destination', { exact: false })).toBeVisible()
  expect(send).not.toHaveBeenCalled()
  fireEvent.click(screen.getByText('Confirm order'))
  expect(send).toHaveBeenCalledExactlyOnceWith('Yes, confirm this order')
})
it('opens a distinct second dialog without auto-approval', () => {
  const send = vi.fn()
  render(
    <Approval
      prompt={{ ...prompt, prompt_id: 'other', stage: 'AWAITING_ADDITIONAL_APPROVAL', total: 2100 }}
      send={send}
      edit={vi.fn()}
    />,
  )
  expect(screen.getByRole('dialog')).toHaveTextContent('₹2,100')
  expect(send).not.toHaveBeenCalled()
  fireEvent.click(screen.getByText('Approve ₹2,100 again'))
  expect(send).toHaveBeenCalledOnce()
})
it('never exposes private arguments in expandable traces', () => {
  const trace = {
    tool: 'place_order',
    index: 1,
    arguments: { confirmation_id: 'secret-value', authorization: 'private-value' },
    result: { reasoning: 'sensitive', total: 686 },
    duration_ms: 94,
    status: 'completed',
  }
  const { container } = render(
    <Traces
      events={[
        {
          type: 'tool_completed',
          data: trace,
          run_id: 'sample',
          conversation_id: 'test',
          sequence: 1,
          timestamp: new Date().toISOString(),
        } as Frame,
      ]}
    />,
  )
  expect(container.textContent).toContain('total = 686')
  expect(container.textContent).not.toMatch(/secret-value|private-value|sensitive/)
})
it('renders recorded events and halts tracking for both terminal states', () => {
  const order = {
    status: 'CANCELLED',
    events: [
      { status: 'PLACED', occurred_at: '2026-01-01T00:00Z' },
      { status: 'CANCELLED', occurred_at: '2026-01-01T00:01Z' },
    ],
  } as Order
  render(<Timeline order={order} />)
  expect(screen.getByText(/Cancelled/)).toBeVisible()
  expect(screen.queryByText('Delivered')).toBeNull()
  expect(terminal('CANCELLED')).toBe(true)
  expect(terminal('DELIVERED')).toBe(true)
  expect(terminal('PLACED')).toBe(false)
})
