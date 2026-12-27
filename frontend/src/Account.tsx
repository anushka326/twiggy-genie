import { useState, type FormEvent } from 'react'
import { Link, useLocation } from 'react-router-dom'
import { useQueryClient } from '@tanstack/react-query'
import { ArrowRight, Eye, EyeOff } from 'lucide-react'
import { DeliveryPin } from './DeliveryPin'
import { Allergens, Brand, Loading, Notice, Problem } from './ui'
import { api, issue } from './api'
import { cities, diets, type Settings, type Diet, type Profile } from './types'
import { profileUrl, useProfile, cartUrl } from './state'
import { GenieMemory } from './Memory'
type Mode = 'login' | 'signup' | 'profile'
function Preferences({
  initial,
  save,
  busy,
}: {
  initial?: Profile
  save: (p: Settings) => void
  busy: boolean
}) {
  const [allergens, setTags] = useState(initial?.allergens || [])
  const [city, setCity] = useState(initial?.city || '')
  const [review, setReview] = useState(false)
  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    if (busy || review) return
    const f = new FormData(e.currentTarget)
    save({
      city: String(f.get('city')),
      address: String(f.get('address')).trim(),
      lat: Number(f.get('lat')),
      lng: Number(f.get('lng')),
      diet: f.get('diet') as Diet,
      budget: Number(f.get('budget')),
      allergens,
    })
  }
  return (
    <form onSubmit={submit} className="stack">
      <div className="pair">
        <label>
          City
          <select
            name="city"
            value={city}
            required
            onChange={(e) => setCity(e.target.value)}
          >
            <option value="" disabled>
              Choose city
            </option>
            {cities.map((c) => (
              <option key={c}>{c}</option>
            ))}
          </select>
        </label>
        <label>
          Default budget (₹)
          <input
            type="number"
            name="budget"
            min={1}
            max={2147483647}
            defaultValue={initial?.budget || 500}
            required
          />
        </label>
      </div>
      <label>
        Delivery address
        <input
          required
          name="address"
          autoComplete="street-address"
          maxLength={500}
          pattern=".*\S.*"
          defaultValue={initial?.address || ''}
          placeholder="Area, building and street"
        />
      </label>
      <DeliveryPin initial={initial} city={city} saving={busy} onHold={setReview} />
      <label>
        Diet
        <select name="diet" defaultValue={initial?.diet || ''} required>
          <option value="" disabled>
            Choose diet
          </option>
          {Object.entries(diets).map(([k, v]) => (
            <option value={k} key={k}>
              {v}
            </option>
          ))}
        </select>
      </label>
      <Allergens active={allergens} set={setTags} />
      <small>Matching uses catalogue tags. Real-world allergen safety cannot be guaranteed.</small>
      <button disabled={busy || review} className="btn">
        {busy ? 'Saving…' : initial ? 'Save preferences' : 'Create account'}
        <ArrowRight size={18} />
      </button>
    </form>
  )
}
function ProfileForm() {
  const profile = useProfile(),
    cache = useQueryClient()
  const [busy, setBusy] = useState(false),
    [error, setError] = useState(''),
    [saved, setSaved] = useState(false)
  async function update(data: Settings) {
    setBusy(true)
    setSaved(false)
    setError('')
    try {
      const p = await api<Profile>('/api/profile', 'PUT', data)
      await cache.cancelQueries({ queryKey: [profileUrl] })
      cache.setQueryData([profileUrl], p)
      cache.invalidateQueries({ queryKey: [cartUrl] })
      cache.invalidateQueries({ queryKey: ['history'] })
      cache.removeQueries({
        predicate: (q) => !q.isActive() && String(q.queryKey[0]).startsWith('/api/restaurants'),
      })
      cache.invalidateQueries({
        predicate: (q) => String(q.queryKey[0]).startsWith('/api/restaurants'),
      })
      setSaved(true)
    } catch (e) {
      setError(issue(e))
    } finally {
      setBusy(false)
    }
  }
  return (
    <main className="profile panel">
      <h1>Your preferences</h1>
      <p className="muted">
        Saved preferences apply to every order. Saving changes requires a new checkout preview.
      </p>
      {profile.data ? (
        <Preferences key={profile.data.version} initial={profile.data} busy={busy} save={update} />
      ) : profile.error ? (
        <Problem error={profile.error} retry={profile.refetch} />
      ) : (
        <Loading />
      )}
      {saved && (
        <p role="status" className="positive">
          Preferences saved · <Link to="/discover?sort=distance" className="link">See nearest restaurants</Link>
        </p>
      )}
      {error && <Notice>{error}</Notice>}
      {profile.data && <GenieMemory />}
    </main>
  )
}
export default function Account({
  mode,
  expired,
  signedIn,
}: {
  mode: Mode
  expired?: boolean
  signedIn?: (token: string) => void
}) {
  const location = useLocation()
  const [credentials, setCredentials] = useState({ email: '', password: '' })
  const [step, next] = useState(false),
    [visible, show] = useState(false),
    [busy, setBusy] = useState(false),
    [waking, setWaking] = useState(false),
    [error, setError] = useState('')
  if (mode === 'profile') return <ProfileForm />
  const login = mode === 'login'
  async function submit(profile?: Settings) {
    if (busy) return
    setBusy(true)
    setWaking(false)
    setError('')
    const timer = window.setTimeout(() => setWaking(true), 4000)
    try {
      const result = await api<{ access_token: string }>(
        '/api/auth/' + mode,
        'POST',
        {
          email: credentials.email.trim(),
          password: credentials.password,
          profile,
        },
        undefined,
        70000,
      )
      signedIn?.(result.access_token)
    } catch (e) {
      setError(issue(e))
    } finally {
      window.clearTimeout(timer)
      setWaking(false)
      setBusy(false)
    }
  }
  return (
    <main className="account">
      <div className="auth-art">
        <img alt="Paneer biryani with fresh herbs" src="/food/feast.webp" />
        <div>
          Good food,
          <br />
          <em>your way.</em>
        </div>
      </div>
      <div className="auth-content">
        <Brand />
        <div className="auth-form">
          {expired && <Notice>Your session ended. Please sign in again.</Notice>}
          <nav className="auth-tabs" aria-label="Account mode">
            <Link
              state={location.state}
              className={!login ? 'active' : undefined}
              aria-current={!login ? 'page' : undefined}
              to="/signup"
            >
              Sign up
            </Link>
            <Link
              state={location.state}
              className={login ? 'active' : undefined}
              aria-current={login ? 'page' : undefined}
              to="/login"
            >
              Log in
            </Link>
          </nav>
          {!login && <span className="overline">Step {step ? '2' : '1'} of 2</span>}
          <h1>{login ? 'Welcome back' : step ? 'Make it yours' : 'Meet your Genie'}</h1>
          <p>
            {login
              ? 'Sign in to your conversations and cart.'
              : step
                ? 'Tell Genie where to look and what to avoid.'
                : 'Create an account to start ordering.'}
          </p>
          {step ? (
            <>
              <Preferences busy={busy} save={submit} />
              <button className="link mt-3" disabled={busy} onClick={() => next(false)}>
                Back to account details
              </button>
            </>
          ) : (
            <form
              className="stack"
              onSubmit={(e) => {
                e.preventDefault()
                if (login) void submit()
                else next(true)
              }}
            >
              <label>
                Email address
                <input
                  required
                  autoComplete="email"
                  type="email"
                  placeholder="you@example.com"
                  value={credentials.email}
                  onChange={(e) => setCredentials({ ...credentials, email: e.target.value })}
                />
              </label>
              <label>
                Password
                <span className="password">
                  <input
                    required
                    minLength={login ? 1 : 8}
                    maxLength={256}
                    type={visible ? 'text' : 'password'}
                    autoComplete={login ? 'current-password' : 'new-password'}
                    placeholder={login ? 'Your password' : 'At least 8 characters'}
                    value={credentials.password}
                    onChange={(e) => setCredentials({ ...credentials, password: e.target.value })}
                  />
                  <button
                    aria-label={visible ? 'Hide password' : 'Show password'}
                    type="button"
                    onClick={() => show(!visible)}
                  >
                    {visible ? <EyeOff /> : <Eye />}
                  </button>
                </span>
              </label>
              <button disabled={busy} className="btn">
                {busy ? 'Signing in…' : login ? 'Log in' : 'Continue'}
                <ArrowRight size={18} />
              </button>
            </form>
          )}
          {waking && (
            <p role="status" className="muted mt-2">
              Waking up the server… this can take up to 50 seconds on the free tier.
            </p>
          )}
          {error && (
            <Notice>
              {error}{' '}
              {!login && /already registered/i.test(error) && (
                <Link state={location.state} className="link" to="/login">
                  Log in instead
                </Link>
              )}
            </Notice>
          )}
          <p className="switch">
            {login ? 'New to Twiggy Genie?' : 'Already have an account?'}{' '}
            <Link state={location.state} className="link" to={login ? '/signup' : '/login'}>
              {login ? 'Sign up' : 'Log in'}
            </Link>
          </p>
        </div>
      </div>
    </main>
  )
}
