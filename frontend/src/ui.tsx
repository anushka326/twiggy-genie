import { useEffect, useRef, useState, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { AlertCircle, LoaderCircle, Minus, Plus, X } from 'lucide-react'
import { issue } from './api'
import { tags } from './types'
export function Brand() {
  return (
    <Link className="brand flex items-center" to="/">
      <img width="42" height="42" src="/genie.svg" alt="" />
      Twiggy<span>Genie</span>
    </Link>
  )
}
export function Food({
  name,
  category = '',
  className = '',
}: {
  name: string
  category?: string
  className?: string
}) {
  const [failed, setFailed] = useState(false)
  const categories: [RegExp, string][] = [
    [/dosa|uttapam/i, 'dosa'],
    [/idli|vada|upma/i, 'idli'],
    [/biryani/i, 'feast'],
    [/rice|pulao|khichdi/i, 'rice'],
    [/noodles|hakka|chow/i, 'noodles'],
    [/prawn|shrimp/i, 'prawn'],
    [/chaat|puri|pav|samosa/i, 'chaat'],
    [/jamun|kheer|custard|kulfi|halwa/i, 'dessert'],
    [/salad|bowl/i, 'salad'],
    [/masala|curry|paneer|chole|dal /i, 'curry'],
  ]
  const defaults: Record<string, string> = {
    'South Indian': 'dosa',
    Chinese: 'noodles',
    'Street Food': 'chaat',
    Healthy: 'salad',
    Biryani: 'feast',
    'North Indian': 'curry',
    Desserts: 'dessert',
    Seafood: 'prawn',
  }
  const src = categories.find(([pattern]) => pattern.test(name))?.[1] || defaults[category]
  return (
    <img
      className={'food ' + className}
      loading="lazy"
      src={failed || !src ? '/genie.svg' : '/food/' + src + '.webp'}
      alt=""
      title="Representative image"
      onError={() => setFailed(true)}
    />
  )
}
export function Notice({ children, retry }: { children: ReactNode; retry?: () => void }) {
  return (
    <div className="notice" role="alert">
      <AlertCircle size={18} />
      <div>
        {children}{' '}
        {retry && (
          <button className="link" onClick={retry}>
            Try again
          </button>
        )}
      </div>
    </div>
  )
}
export function Problem({ error, retry }: { error: unknown; retry?: () => void }) {
  return <Notice retry={retry}>{issue(error)}</Notice>
}
export function Loading({ label = 'Loading…' }: { label?: string }) {
  return (
    <span className="flex items-center gap-2 muted" role="status">
      <LoaderCircle size={18} className="animate-spin" />
      {label}
    </span>
  )
}
export function Skeleton() {
  return (
    <div className="grid cards" role="status" aria-label="Loading results">
      {Array.from({ length: 6 }, (_, i) => (
        <div className="skeleton" key={i} />
      ))}
    </div>
  )
}
export function Modal({
  title,
  children,
  close,
  side = '',
}: {
  title: string
  children: ReactNode
  close: () => void
  side?: 'left' | 'right' | ''
}) {
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const dialog = ref.current!
    dialog.showModal()
    return () => dialog.close()
  }, [])
  return (
    <dialog
      ref={ref}
      aria-label={title}
      className={side}
      onCancel={close}
      onClick={(e) => {
        if (e.target === ref.current) close()
      }}
    >
      <div className="dialog-body">
        <div className="row">
          <h2>{title}</h2>
          <button aria-label="Close" className="icon" onClick={close}>
            <X />
          </button>
        </div>
        {children}
      </div>
    </dialog>
  )
}
export function Stepper({
  value,
  change,
  disabled = false,
  label,
}: {
  value: number
  change: (count: number) => void
  disabled?: boolean
  label: string
}) {
  return (
    <div className="stepper">
      <button
        disabled={disabled || value <= 1}
        onClick={() => change(value - 1)}
        aria-label={'Decrease ' + label}
      >
        <Minus size={15} />
      </button>
      <strong>{value}</strong>
      <button
        disabled={disabled || value >= 99}
        onClick={() => change(value + 1)}
        aria-label={'Increase ' + label}
      >
        <Plus size={15} />
      </button>
    </div>
  )
}
export const tagName = (s: string) => s.replace('_', ' ')
export function Allergens({ active, set }: { active: string[]; set: (a: string[]) => void }) {
  return (
    <fieldset>
      <legend>Exclude allergens</legend>
      <div className="chips">
        {tags.map((tag) => (
          <button
            key={tag}
            type="button"
            aria-pressed={active.includes(tag)}
            onClick={() =>
              set(active.includes(tag) ? active.filter((t) => t !== tag) : [...active, tag])
            }
          >
            {tagName(tag)}
          </button>
        ))}
      </div>
    </fieldset>
  )
}
export function time(iso: string) {
  return new Date(iso).toLocaleTimeString('en-IN', { hour: 'numeric', minute: '2-digit' })
}
