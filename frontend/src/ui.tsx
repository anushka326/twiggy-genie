import { useEffect, useRef, useState, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { AlertCircle, LoaderCircle, Minus, Plus, X } from 'lucide-react'
import { issue } from './api'
import { tags, type DietInfo } from './types'
import { dishPhoto, restaurantPhoto, neutral } from './imagery'
export function Brand() {
  return (
    <Link className="brand flex items-center" to="/">
      <img width="42" height="42" src="/genie.svg" alt="" />
      Twiggy<span>Genie</span>
    </Link>
  )
}
function Photo({
  src,
  cover = false,
  className = '',
}: {
  src: string
  cover?: boolean
  className?: string
}) {
  const [failed, setFailed] = useState('')
  const fallback = failed === src || src === neutral
  return (
    <img
      className={(cover ? 'cover ' : 'food ') + className}
      loading="lazy"
      decoding="async"
      width={cover ? 376 : 305}
      height={cover ? 248 : 305}
      src={fallback ? neutral : src}
      alt=""
      title={
        fallback
          ? 'Photo unavailable'
          : cover
            ? 'Representative restaurant image'
            : 'Representative dish image'
      }
      onError={fallback ? undefined : () => setFailed(src)}
    />
  )
}
export function Food({
  item,
  className,
}: {
  item: Pick<DietInfo, 'veg_type'> & { name: string }
  className?: string
}) {
  return <Photo src={dishPhoto(item.name, item.veg_type)} className={className} />
}
export function RestaurantImage({ id, cuisine }: { id: string; cuisine: string }) {
  return <Photo src={restaurantPhoto(id, cuisine)} cover />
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
