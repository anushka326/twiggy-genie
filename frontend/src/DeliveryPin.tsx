import { useEffect, useRef, useState } from 'react'
import { LocateFixed, MapPin, X } from 'lucide-react'
import type { Profile } from './types'

type Pin = { lat: string; lng: string }
type Fix = Pin & { accuracy?: number }

// Rounded means of the official synthetic restaurant coordinates. Only a local
// consistency hint. Distances, eligibility and ETA always come from commerce.
const centres: Record<string, [number, number]> = {
  Bengaluru: [12.97, 77.59], Chennai: [13.07, 80.27], Delhi: [28.62, 77.21],
  Hyderabad: [17.39, 78.48], Mumbai: [19.06, 72.88], Pune: [18.51, 73.87],
}

export function nearbyCity({ lat, lng }: Pin) {
  if (!lat || !lng) return
  return Object.keys(centres).find((city) => {
    const [y, x] = centres[city]
    return Math.abs(Number(lat) - y) <= 0.5 && Math.abs(Number(lng) - x) <= 0.5
  })
}

const failures: Record<number, string> = {
  1: 'Location permission denied. You can allow it in site settings or enter coordinates manually.',
  2: 'Your device could not find a location. Check location services or enter coordinates manually.',
  3: 'Location request timed out. Try again or enter coordinates manually.',
}

export function DeliveryPin({ initial, city, saving, onHold }: {
  initial?: Profile
  city: string
  saving: boolean
  onHold: (active: boolean) => void
}) {
  const [pin, setPin] = useState<Pin>({
    lat: String(initial?.lat ?? ''), lng: String(initial?.lng ?? ''),
  })
  const [pending, setPending] = useState(false)
  const [fix, setFix] = useState<Fix>()
  const [note, setNote] = useState('')
  const request = useRef(0)
  const timer = useRef<number | undefined>(undefined)
  useEffect(() => () => {
    request.current++
    window.clearTimeout(timer.current)
  }, [])

  function reset(message = '') {
    request.current++
    window.clearTimeout(timer.current)
    setPending(false)
    setFix(undefined)
    onHold(false)
    setNote(message)
  }

  function locate() {
    if (window.isSecureContext === false) {
      reset('Location needs HTTPS or localhost. Enter coordinates manually.')
      return
    }
    const id = ++request.current
    function fail(code: number) {
      if (request.current === id) reset(failures[code] || failures[2])
    }
    try {
      if (!navigator.geolocation) {
        reset('This browser does not support location. Enter coordinates manually.')
        return
      }
      setPending(true)
      setNote('Waiting for your browser…')
      onHold(true)
      // The browser's own timeout can exclude time spent in the permission prompt.
      timer.current = window.setTimeout(() => fail(3), 20000)
      navigator.geolocation.getCurrentPosition(
        ({ coords: { latitude, longitude, accuracy } }) => {
          if (request.current !== id) return
          if (!Number.isFinite(latitude) || !Number.isFinite(longitude) ||
              Math.abs(latitude) > 90 || Math.abs(longitude) > 180) return fail(2)
          window.clearTimeout(timer.current)
          request.current++
          setPending(false)
          setNote('')
          setFix({
            lat: latitude.toFixed(5), lng: longitude.toFixed(5),
            accuracy: Number.isFinite(accuracy) && accuracy > 0 ? Math.ceil(accuracy) : undefined,
          })
        },
        (error) => fail(error.code),
        { enableHighAccuracy: true, maximumAge: 0, timeout: 12000 },
      )
    } catch {
      fail(2)
    }
  }

  const hint = nearbyCity(fix || pin)
  const mismatch = Boolean(pin.lat && pin.lng && city && hint !== city && !fix)
  return (
    <section className="delivery-pin stack" aria-label="Delivery pin">
      <div className="row flex-wrap gap-2">
        <b>Delivery pin</b>
        {pending || fix ? (
          <button type="button" className="link" onClick={() => reset('Original fields kept.')}>
            <X size={15} /> {pending ? 'Cancel lookup' : 'Discard reading'}
          </button>
        ) : (
          <button type="button" className="link" onClick={locate} disabled={saving}>
            <LocateFixed size={16} /> Use my current location
          </button>
        )}
      </div>
      <small>One browser reading. Your real coordinates go to Twiggy only when you save.
        You can enter a test pin instead.</small>
      {fix && (
        <div className="pin-review stack">
          <b><MapPin size={16} /> Review detected pin</b>
          <span>{fix.lat}, {fix.lng}</span>
          <small role="status">
            {fix.accuracy ? 'Accuracy about ' + fix.accuracy + ' m. ' : 'Accuracy unknown. '}
            {(!fix.accuracy || fix.accuracy > 1000) && 'This pin may be imprecise. Check it or enter a better one. '}
            {hint ? 'Near the ' + hint + ' catalogue.' : 'Outside the six catalogue areas.'}
            {' '}Choose your city and enter the area yourself.
          </small>
          <button type="button" className="outline" onClick={() => {
            setPin({ lat: fix.lat, lng: fix.lng })
            reset('Pin copied. Check the city and address, then save the form.')
          }}>Use these coordinates</button>
        </div>
      )}
      <div className="pair">
        {(['lat', 'lng'] as const).map((key, i) => (
          <label key={key}>
            {i ? 'Longitude' : 'Latitude'}
            <input name={key} type="number" step="any" min={i ? -180 : -90}
              max={i ? 180 : 90} required value={pin[key]} readOnly={saving}
              onChange={(event) => {
                reset()
                setPin({ ...pin, [key]: event.target.value })
              }} />
          </label>
        ))}
      </div>
      {note && <small role="status">{note}</small>}
      {mismatch && (
        <div role="alert" className="pin-warning">
          {hint ? 'This pin looks closer to the ' + hint + ' catalogue.' : 'This pin looks outside all supported cities.'}
          {' '}Check the city and pin. Distances and simulated times may be unrealistic.
        </div>
      )}
      <small>Restaurant pins are synthetic. Change both coordinates when you change the delivery address.</small>
    </section>
  )
}
