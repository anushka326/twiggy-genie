import { Component, lazy, Suspense, useState, useEffect, type ReactNode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Routes, Route, Navigate, useLocation } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { member, sessionKey } from './api'
import { Loading } from './ui'
import Landing from './Landing'
import '@fontsource-variable/plus-jakarta-sans'
import '@fontsource/dm-serif-display/latin-400-italic.css'
import './styles.css'
const Account = lazy(() => import('./Account'))
const Shell = lazy(() => import('./Shell'))
const Chat = lazy(() => import('./Chat'))
const Catalogue = lazy(() => import('./Catalogue'))
const Orders = lazy(() => import('./Orders'))
const Hub = lazy(() => import('./Hub'))
class Boundary extends Component<{ children: ReactNode }> {
  state = { broken: false }
  static getDerivedStateFromError() {
    return { broken: true }
  }
  render() {
    return this.state.broken ? (
      <main className="wrap section">
        <h1>Something went wrong</h1>
        <p>Reload to check your saved activity before making changes.</p>
        <button className="btn" onClick={() => location.reload()}>
          Reload
        </button>
      </main>
    ) : (
      this.props.children
    )
  }
}
export function App() {
  const [auth, setAuth] = useState(() => !!member()),
    [expired, setExpired] = useState(false)
  const [cache] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: { retry: false, staleTime: 15000, refetchOnWindowFocus: 'always' },
          mutations: { retry: false },
        },
      }),
  )
  const location = useLocation()
  function logout() {
    sessionStorage.removeItem(sessionKey)
    sessionStorage.removeItem('lastChat')
    cache.clear()
    setAuth(false)
  }
  useEffect(() => {
    function expire() {
      sessionStorage.removeItem(sessionKey)
      sessionStorage.removeItem('lastChat')
      cache.clear()
      setAuth(false)
      setExpired(true)
    }
    window.addEventListener('session-end', expire)
    return () => window.removeEventListener('session-end', expire)
  }, [cache])
  useEffect(() => {
    if (!location.hash) window.scrollTo(0, 0)
  }, [location.pathname, location.hash])
  const previous = location.state?.from
  const destination =
    typeof previous === 'string' && /^\/(chat|discover|restaurant|orders|profile)(\/|$)/.test(previous)
      ? previous
      : '/chat'
  const account = (mode: 'login' | 'signup') =>
    auth ? (
      <Navigate replace to={destination} />
    ) : (
      <Account
        key={mode}
        mode={mode}
        expired={expired}
        signedIn={(token) => {
          cache.clear()
          sessionStorage.setItem(sessionKey, token)
          setExpired(false)
          setAuth(true)
        }}
      />
    )
  return (
    <QueryClientProvider client={cache}>
      <Boundary key={auth ? 'member' : 'guest'}>
        <Suspense
          fallback={
            <div className="section wrap">
              <Loading />
            </div>
          }
        >
          <Routes>
            <Route path="/" element={<Landing />} />
            <Route path="/mcp" element={<Hub />} />
            <Route path="/login" element={account('login')} />
            <Route path="/signup" element={account('signup')} />
            <Route
              element={
                auth ? (
                  <Shell logout={logout} />
                ) : (
                  <Navigate replace to="/login" state={{ from: location.pathname }} />
                )
              }
            >
              <Route path="/chat/:cid?" element={<Chat />} />
              <Route path="/discover" element={<Catalogue />} />
              <Route path="/restaurant/:id" element={<Catalogue />} />
              <Route path="/orders/:orderId?" element={<Orders />} />
              <Route path="/profile" element={<Account mode="profile" />} />
            </Route>
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </Suspense>
      </Boundary>
    </QueryClientProvider>
  )
}
const root = document.getElementById('root')
if (root)
  createRoot(root).render(
    <BrowserRouter>
      <App />
    </BrowserRouter>,
  )
