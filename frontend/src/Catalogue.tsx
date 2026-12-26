import { useEffect, useState } from 'react'
import { useParams, Link, useSearchParams } from 'react-router-dom'
import {
  Clock3,
  MapPin,
  Navigation,
  Flame,
  Plus,
  Search,
  SlidersHorizontal,
  Star,
  ArrowLeft,
  ArrowRight,
} from 'lucide-react'
import { Allergens, Food, RestaurantImage, Problem, Skeleton, Stepper, tagName } from './ui'
import { distanceLabel } from './imagery'
import {
  type Card,
  type Dish,
  type Limits,
  type Menu,
  type Results,
  diets,
  type Diet,
} from './types'
import { inr } from './api'
import { useShop, useGet, useProfile, menuPath } from './state'
const cuisines = [
  'South Indian',
  'North Indian',
  'Chinese',
  'Biryani',
  'Street Food',
  'Healthy',
  'Desserts',
  'Seafood',
]
function Location({
  city,
  km,
  approximate,
}: {
  city?: string
  km?: number
  approximate?: boolean
}) {
  return (
    <div className="stats place">
      <span>
        <MapPin />
        {city || 'City unavailable'}
      </span>
      <span>
        <Navigation />
        {distanceLabel(km)}
        {approximate ? ' from estimated city pin' : ''}
      </span>
    </div>
  )
}
export function DishCard({
  dish,
  category,
  profileVersion,
  closed = false,
  send,
  limits,
  disabled,
}: {
  dish: Dish | Card
  category: string
  profileVersion?: number
  closed?: boolean
  send?: (m: string) => void
  limits?: Limits
  disabled?: boolean
}) {
  const { edit, busy } = useShop()
  const [qty, set] = useState(1)
  const historical =
    'restaurant' in dish && profileVersion !== undefined && dish.profile_version !== profileVersion
  return (
    <article className={'dish panel ' + (send ? 'recommend' : '')}>
      <Food item={dish} />
      <div className="dish-info stack">
        <div className="row">
          <span className={'diet ' + dish.veg_type}>
            {dish.veg_type === 'veg' ? 'Veg' : dish.veg_type === 'egg' ? 'Egg' : 'Non-veg'}
            {dish.jain_friendly && ' · Jain'}
          </span>
          <small>{dish.id}</small>
        </div>
        <h3>{dish.name}</h3>
        {'restaurant' in dish && (
          <>
            <Link className="link venue-link" to={'/restaurant/' + dish.restaurant_id}>
              <RestaurantImage id={dish.restaurant_id} cuisine={category} />
              {dish.restaurant} · {category} <ArrowRight size={14} />
            </Link>
            {historical ? (
              <small>Saved suggestion. Open the menu for current estimates.</small>
            ) : (
              <>
                <Location
                  city={dish.city}
                  km={dish.distance_km}
                  approximate={dish.approximate_location}
                />
                <small>Approximate straight-line distance · Simulated ETA</small>
              </>
            )}
          </>
        )}
        <div className="stats">
          <span>
            <Star />
            {dish.rating}
          </span>
          {!historical && (
            <span>
              <Clock3 />
              {dish.eta_minutes} min
            </span>
          )}
          <span>
            <Flame />
            {dish.spice_level}/5
          </span>
        </div>
        <small>
          {dish.allergens.length
            ? 'Contains ' + dish.allergens.map(tagName).join(', ')
            : 'No allergens listed'}
        </small>
        <div className="row mt-auto">
          <strong>{inr(dish.price)}</strong>
          {!send && !closed && <Stepper label={dish.name} value={qty} change={set} />}
          <button
            className="btn compact"
            aria-label={'Add ' + dish.name}
            disabled={busy || closed || disabled || historical}
            onClick={() =>
              send
                ? send('Add ' + dish.id)
                : edit({ action: 'add', dish_id: dish.id, quantity: qty, limits })
            }
          >
            {closed ? (
              'Closed'
            ) : (
              <>
                <Plus size={16} /> Add
              </>
            )}
          </button>
        </div>
      </div>
    </article>
  )
}
function filtersOf(params: URLSearchParams): Limits {
  const f: Limits = { exclude_allergens: params.getAll('exclude_allergens') }
  if (params.has('diet')) f.diet = params.get('diet') as Diet
  for (const k of ['max_total', 'max_eta_minutes', 'min_spice', 'max_spice'] as const)
    if (params.has(k)) f[k] = Number(params.get(k))
  return f
}
export default function Catalogue() {
  const { id } = useParams()
  return <Browse key={id || 'discover'} />
}
function Browse() {
  const { id } = useParams(),
    [params, setParams] = useSearchParams()
  const [search, setSearch] = useState(params.get('query') || '')
  const { data: p } = useProfile()
  const filters = new URLSearchParams(params)
  if (!id && filters.get('is_open') === 'all') {
    filters.delete('is_open')
    filters.set('open_only', 'false')
  }
  function field(k: string, v: string) {
    const copy = new URLSearchParams(params)
    if (v) copy.set(k, v)
    else copy.delete(k)
    if (k !== 'offset') copy.delete('offset')
    setParams(copy, { replace: true })
  }
  useEffect(() => {
    if (search.trim() === (params.get('query') || '')) return
    const timer = setTimeout(() => {
      const copy = new URLSearchParams(params)
      copy.delete('offset')
      if (search.trim()) copy.set('query', search.trim())
      else copy.delete('query')
      setParams(copy, { replace: true })
    }, 320)
    return () => clearTimeout(timer)
  }, [search, params, setParams])
  const limits = filtersOf(filters)
  const menuId = id ? menuPath(id) : ''
  const restaurant = useGet<Menu>(id ? menuId + '?' + filters : '')
  const page = Number(params.get('offset') || 0)
  const pageSize = 12
  filters.set('limit', String(pageSize))
  const list = useGet<Results>(id ? '' : '/api/restaurants?' + filters)
  const result = id ? restaurant : list
  const venue = restaurant.data?.restaurant
  const sets = ['jain', 'veg', 'eggetarian', 'nonveg']
  const fieldInput = (k: string, label: string, limit?: number) => (
    <label>
      {label}
      <input
        type="number"
        value={params.get(k) || ''}
        min={0}
        max={limit}
        step={k === 'min_rating' ? 0.1 : 1}
        onChange={(e) => field(k, e.target.value)}
        placeholder="Any"
      />
    </label>
  )
  const carry = new URLSearchParams(params)
  for (const k of ['query', 'offset', 'cuisine', 'sort', 'is_open', 'min_rating', 'open_only'])
    carry.delete(k)
  return (
    <main className="wrap catalogue">
      <div className="row">
        {id ? (
          <Link to="/discover" className="link">
            <ArrowLeft size={16} /> All restaurants
          </Link>
        ) : (
          <span className="overline">Explore your city</span>
        )}
        <Link className="link" to="/profile">
          {p?.city} · Edit location
        </Link>
      </div>
      {venue ? (
        <header className="venue-header panel">
          <RestaurantImage id={venue.id} cuisine={venue.cuisine} />
          <div className="venue-copy">
            <div className="stats">
              <span className="overline">{venue.cuisine}</span>
              <span>
                <Star />
                {venue.rating}
              </span>
              <span>
                {venue.is_open ? 'Open' : 'Closed'} · {venue.open_hours}
              </span>
            </div>
            <h1>{venue.name}</h1>
            <Location
              city={venue.city}
              km={restaurant.data?.distance_km}
              approximate={restaurant.data?.approximate_location}
            />
            <div className="stats venue-eta">
              <span>
                <Clock3 />
                {!venue.is_open
                  ? 'Delivery unavailable'
                  : restaurant.data?.eta_minutes != null
                    ? 'From ' + restaurant.data.eta_minutes + ' min'
                    : 'No matching ETA'}
              </span>
              <span>Exact address and locality unavailable</span>
            </div>
          </div>
        </header>
      ) : (
        <h1>{id ? 'Restaurant menu' : 'Discover restaurants'}</h1>
      )}
      <p className="muted">
        Restaurants and dishes come from the official competition dataset. Photos are representative.
        Approximate straight-line distances use your pin and synthetic restaurant locations.
        Simulated ETAs exclude traffic.
      </p>
      <div className="filters panel">
        <div className="search-row">
          <label className="search">
            <Search />
            <input
              aria-label={id ? 'Search menu' : 'Search restaurants or dishes'}
              placeholder={id ? 'Search this menu' : 'Search restaurants or dishes'}
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              maxLength={120}
            />
          </label>
          {!id && (
            <>
              <select
                aria-label="Cuisine"
                value={params.get('cuisine') || ''}
                onChange={(e) => field('cuisine', e.target.value)}
              >
                <option value="">All cuisines</option>
                {cuisines.map((c) => (
                  <option key={c}>{c}</option>
                ))}
              </select>
              <select
                aria-label="Sort"
                value={params.get('sort') || 'rating'}
                onChange={(e) => field('sort', e.target.value)}
              >
                <option value="rating">Top rated</option>
                <option value="distance">Nearest first</option>
                <option value="eta">Fastest first</option>
                <option value="price">Lowest price</option>
              </select>
            </>
          )}
        </div>
        <details>
          <summary>
            <SlidersHorizontal size={16} />
            More filters
          </summary>
          <div className="filter-grid">
            <label>
              Diet
              <select
                value={params.get('diet') || ''}
                onChange={(e) => field('diet', e.target.value)}
              >
                <option value="">Your profile</option>
                {Object.entries(diets).map(([k, v]) => (
                  <option
                    key={k}
                    value={k}
                    disabled={!!p && sets.indexOf(k) > sets.indexOf(p.diet)}
                  >
                    {v}
                  </option>
                ))}
              </select>
            </label>
            {!id && (
              <>
                <label>
                  Availability
                  <select
                    value={params.get('is_open') || ''}
                    onChange={(e) => field('is_open', e.target.value)}
                  >
                    <option value="">Open now</option>
                    <option value="all">All restaurants</option>
                    <option value="false">Closed</option>
                  </select>
                </label>
                {fieldInput('min_rating', 'Min rating', 5)}
              </>
            )}
            {fieldInput('min_price', 'Min price (₹)')}
            {fieldInput('max_price', 'Max price (₹)')}
            {fieldInput('max_total', 'Budget (₹)', p?.budget)}
            {fieldInput('max_eta_minutes', 'Max ETA (min)')}
            {fieldInput('min_spice', 'Min spice', 5)}
            {fieldInput('max_spice', 'Max spice', 5)}
          </div>
          <Allergens
            active={limits.exclude_allergens || []}
            set={(a) => {
              const copy = new URLSearchParams(params)
              copy.delete('offset')
              copy.delete('exclude_allergens')
              a.forEach((t) => copy.append('exclude_allergens', t))
              setParams(copy, { replace: true })
            }}
          />
        </details>
        <button
          className="link"
          onClick={() => {
            setSearch('')
            setParams({})
          }}
        >
          Clear filters
        </button>
      </div>
      {result.isPending ? (
        <Skeleton />
      ) : result.isError ? (
        <Problem error={result.error} retry={result.refetch} />
      ) : (
        <>
          <div className="cards grid">
            {id
              ? restaurant.data?.dishes.map((d) => (
                  <DishCard
                    key={d.id}
                    dish={d}
                    category={venue!.cuisine}
                    closed={!venue?.is_open}
                    limits={limits}
                  />
                ))
              : list.data?.restaurants.map(
                  ({ restaurant: r, example_dish: d, min_price, eta_minutes, matching_dishes }) => (
                    <Link
                      className="restaurant panel"
                      key={r.id}
                      to={'/restaurant/' + r.id + '?' + carry}
                    >
                      <RestaurantImage id={r.id} cuisine={r.cuisine} />
                      <span className="availability">{r.is_open ? 'Open' : 'Closed'}</span>
                      <div className="stack">
                        <div className="row">
                          <h3>{r.name}</h3>
                          <span className="rating">
                            <Star size={14} fill="currentColor" />
                            {r.rating}
                          </span>
                        </div>
                        <span className="muted">
                          {r.cuisine} · From {inr(min_price)}
                        </span>
                        <Location
                          city={r.city}
                          km={d.distance_km}
                          approximate={list.data?.approximate_location}
                        />
                        <div className="stats">
                          <span>
                            <Clock3 />
                            {r.is_open ? 'From ' + eta_minutes + ' min' : 'Delivery unavailable'}
                          </span>
                          <span>
                            {matching_dishes} matching {matching_dishes === 1 ? 'dish' : 'dishes'}
                          </span>
                        </div>
                        <span className="row link">
                          View menu <ArrowRight size={17} />
                        </span>
                      </div>
                    </Link>
                  ),
                )}
          </div>
          {!(id ? restaurant.data?.dishes.length : list.data?.restaurants.length) && (
            <div className="empty">
              <h2>No matches here</h2>
              <p>
                Try a different search or clear extra filters. Your profile restrictions stay
                active.
              </p>
            </div>
          )}
          {!id && list.data && (
            <div className="row pagination">
              <button
                className="outline"
                disabled={!page}
                onClick={() => field('offset', String(Math.max(0, page - pageSize)))}
              >
                Previous
              </button>
              {list.data.total_matches
                ? `Showing ${page + 1}–${Math.min(page + pageSize, list.data.total_matches)} of ${list.data.total_matches} restaurants`
                : '0 results'}
              <button
                className="outline"
                disabled={page + pageSize >= list.data.total_matches}
                onClick={() => field('offset', String(page + pageSize))}
              >
                Next
              </button>
            </div>
          )}
        </>
      )}
    </main>
  )
}
