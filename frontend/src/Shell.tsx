import { useState, useEffect, useRef, Suspense } from 'react'
import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import { useQueryClient } from '@tanstack/react-query'
import {
  ShoppingBag,
  Compass,
  ReceiptText,
  MessagesSquare,
  LogOut,
  MapPin,
  Settings2,
  Menu,
  Trash2,
  ArrowRight,
  RefreshCw,
  Clock3,
  ShoppingBasket,
  CodeXml,
} from 'lucide-react'
import { api, issue, chats, inr } from './api'
import { nearbyCity } from './DeliveryPin'
import { ShopContext, useShop, useGet, useProfile, useVenue, cartUrl, type Change } from './state'
import { Brand, Food, Loading, Modal, Problem, Stepper, tagName } from './ui'
import { diets, type Cart, type Chat } from './types'
export function Budget({ cart, budget }: { cart: Cart; budget: number }) {
  const cap = cart.limits.max_total ?? budget,
    left = cap - cart.total
  return (
    <div className="budget">
      <div className="row">
        <b>Budget · {inr(cap)}</b>
        <span>
          {inr(Math.abs(left))} {left < 0 ? 'over' : 'left'}
        </span>
      </div>
      <progress aria-label="Budget used" max={cap || 1} value={Math.min(cart.total, cap)} />
    </div>
  )
}
export function CartPanel({ close }: { close?: () => void }) {
  const { cart, busy, review, edit, sync } = useShop()
  const venue = useVenue(cart?.restaurant_id)
  const [confirm, setConfirm] = useState(false)
  const { data: profile } = useProfile()
  const { error, isFetching } = useGet<{ cart: Cart }>(cartUrl)
  return (
    <div className="cart stack">
      <div className="row">
        <h2 className="flex items-center gap-2">
          <ShoppingBag />
          Your cart
        </h2>
        <button className="icon" onClick={sync} disabled={isFetching} aria-label="Refresh cart">
          <RefreshCw size={17} className={isFetching ? 'animate-spin' : ''} />
        </button>
      </div>
      {error ? (
        <Problem error={error} retry={sync} />
      ) : !cart ? (
        <Loading />
      ) : !cart.items.length ? (
        <div className="empty-cart">
          <span>
            <ShoppingBasket size={38} />
          </span>
          <h3>Your cart is empty</h3>
          <p>Ask Genie for ideas or explore restaurants near you.</p>
          <Link className="link" to="/discover" onClick={close}>
            Discover food <ArrowRight size={16} />
          </Link>
        </div>
      ) : (
        <>
          <div className="row">
            <strong>{venue?.name || cart.restaurant_id}</strong>
            <button disabled={busy} onClick={() => setConfirm(true)} className="link">
              Clear cart
            </button>
          </div>
          {confirm && (
            <Modal title="Clear your cart?" close={() => setConfirm(false)}>
              <p>This removes all items and invalidates your preview.</p>
              <button
                className="btn"
                onClick={() => {
                  setConfirm(false)
                  edit('clear')
                }}
              >
                Remove all items
              </button>
            </Modal>
          )}
          {cart.items.map((i) => (
            <div className="cart-line" key={i.dish_id}>
              <div className="row item-line">
                <Food item={i} className="thumb" />
                <b>{i.name}</b>
                <b>{inr(i.subtotal)}</b>
              </div>
              <div className="row mt-2">
                <small>{inr(i.unit_price)} each</small>
                <Stepper
                  value={i.quantity}
                  label={i.name}
                  disabled={busy}
                  change={(quantity) => edit({ action: 'set', dish_id: i.dish_id, quantity })}
                />
                <button
                  className="icon"
                  aria-label={'Remove ' + i.name}
                  disabled={busy}
                  onClick={() => edit({ action: 'remove', dish_id: i.dish_id })}
                >
                  <Trash2 size={17} />
                </button>
              </div>
            </div>
          ))}
          {cart.blocked_by && (
            <p role="alert" className="danger">
              Checkout blocked · {cart.blocked_by.replaceAll('_', ' ').toLowerCase()}. Remove
              affected items.
            </p>
          )}
          <div className="row muted">
            <span>Subtotal</span>
            {inr(cart.subtotal)}
          </div>
          <div className="row muted">
            <span className="flex gap-1">
              <Clock3 size={16} /> Simulated ETA
            </span>
            {cart.eta_minutes == null ? 'Unavailable' : cart.eta_minutes + ' min'}
          </div>
          <div className="row total">
            Total <span>{inr(cart.total)}</span>
          </div>
        </>
      )}
      {cart && profile && <Budget cart={cart} budget={profile.budget} />}
      {!!cart?.items.length && (
        <button className="btn" disabled={busy || !!cart.blocked_by || !!error} onClick={review}>
          Review order <ArrowRight size={18} />
        </button>
      )}
      <small>Simulated ordering · No real charges</small>
    </div>
  )
}
const links = [
  { to: '/chat', icon: MessagesSquare, name: 'Genie' },
  { to: '/discover', icon: Compass, name: 'Discover' },
  { to: '/orders', icon: ReceiptText, name: 'Orders' },
  { to: '/profile', icon: Settings2, name: 'Preferences' },
]
export default function Shell({ logout }: { logout: () => void }) {
  const profile = useProfile(),
    cartQuery = useGet<{ cart: Cart }>(cartUrl, 45000)
  const [drawer, setDrawer] = useState(''),
    [toast, notify] = useState(''),
    [busy, setBusy] = useState(false)
  const cache = useQueryClient(),
    lock = useRef(false)
  const location = useLocation(),
    navigate = useNavigate()
  const cart = cartQuery.data?.cart
  function sync() {
    cache.invalidateQueries({ queryKey: [cartUrl] })
    cache.invalidateQueries({ queryKey: ['history'] })
  }
  useEffect(() => {
    setDrawer('')
  }, [location.key])
  useEffect(() => {
    if (toast) {
      const t = setTimeout(() => notify(''), 8000)
      return () => clearTimeout(t)
    }
  }, [toast])
  const chat = location.pathname.startsWith('/chat')
  async function perform(action: () => Promise<void>) {
    if (lock.current) return
    lock.current = true
    setBusy(true)
    try {
      await action()
    } catch (e) {
      notify(issue(e))
      sync()
    } finally {
      lock.current = false
      setBusy(false)
    }
  }
  function edit(command: Change | 'clear') {
    void perform(async () => {
      const updated =
        command === 'clear'
          ? await api<{ cart: Cart }>(cartUrl, 'DELETE')
          : await api<{ cart: Cart }>(cartUrl + '/items', 'POST', {
              ...command,
              request_id: crypto.randomUUID(),
            })
      await cache.cancelQueries({ queryKey: [cartUrl] })
      cache.setQueryData([cartUrl], updated)
      cache.invalidateQueries({ queryKey: ['history'] })
      notify(command === 'clear' ? 'Cart cleared' : 'Cart updated · ' + inr(updated.cart.total))
    })
  }
  function review() {
    void perform(async () => {
      const cid =
        sessionStorage.getItem('lastChat') || (await api<Chat>(chats, 'POST', {})).conversation_id
      navigate('/chat/' + cid, { state: { review: crypto.randomUUID() } })
    })
  }
  const items = cart?.items.reduce((n, i) => n + i.quantity, 0) || 0
  const menu = (
    <>
      {links.map(({ to, icon: Icon, name }) => (
        <NavLink to={to} key={to}>
          <Icon size={18} />
          {name}
        </NavLink>
      ))}
    </>
  )
  const p = profile.data
  return (
    <ShopContext.Provider
      value={{ cart, edit, busy, review, sync, open: () => setDrawer('cart'), logout, notify }}
    >
      <div className={chat ? 'app chat-mode' : 'app'}>
        <header className="app-bar">
          <button
            className="icon small-nav"
            aria-label="Open navigation"
            onClick={() => setDrawer('menu')}
          >
            <Menu />
          </button>
          <Brand />
          <nav>{menu}</nav>
          <div className="flex items-center gap-3 ml-auto">
            <Link to="/profile" className="location" title="Edit delivery location">
              <MapPin size={15} />
              {p?.city}
            </Link>
            <button className="btn compact" onClick={() => setDrawer('cart')}>
              <ShoppingBag size={17} />
              Cart · {items}
            </button>
            <button className="icon desktop" aria-label="Log out" title="Log out" onClick={logout}>
              <LogOut size={19} />
            </button>
          </div>
        </header>
        {p && (
          <Link to="/profile" className="prefs">
            <span>{diets[p.diet]}</span>
            <span>
              {p.allergens.length
                ? 'Avoid ' + p.allergens.map(tagName).join(', ')
                : 'No exclusions'}
            </span>
            <span>{inr(p.budget)} budget</span>
            {nearbyCity({ lat: String(p.lat), lng: String(p.lng) }) !== p.city && (
              <strong>Check your pin · Results may be far from {p.city}</strong>
            )}
          </Link>
        )}
        {drawer && (
          <Modal
            side={drawer === 'menu' ? 'left' : 'right'}
            title={drawer === 'menu' ? 'Navigation' : 'Order details'}
            close={() => setDrawer('')}
          >
            {drawer === 'menu' ? (
              <nav className="stack mobile-links">
                {menu}
                <Link to="/mcp">
                  <CodeXml /> MCP integration
                </Link>
                <button onClick={logout}>
                  <LogOut /> Log out
                </button>
              </nav>
            ) : (
              <>
                {toast && <p role="status">{toast}</p>}
                <CartPanel close={() => setDrawer('')} />
              </>
            )}
          </Modal>
        )}
        {toast && !drawer && (
          <button className="toast" role="status" onClick={() => notify('')}>
            {toast}
          </button>
        )}
        <Suspense
          fallback={
            <div className="wrap section">
              <Loading />
            </div>
          }
        >
          {profile.error ? (
            <Problem error={profile.error} retry={profile.refetch} />
          ) : p ? (
            <Outlet />
          ) : (
            <div className="section wrap">
              <Loading label="Loading your preferences…" />
            </div>
          )}
        </Suspense>
      </div>
    </ShopContext.Provider>
  )
}
