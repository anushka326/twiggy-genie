import { act, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import { DeliveryPin, nearbyCity } from '../src/DeliveryPin'
import type { Profile } from '../src/types'

const initial = { lat: 18.5074, lng: 73.8077 } as Profile
const start = () => fireEvent.click(screen.getByRole('button', { name: 'Use my current location' }))
const mock = () => {
  const getCurrentPosition = vi.fn()
  vi.stubGlobal('navigator', { geolocation: { getCurrentPosition } })
  const hold = vi.fn()
  const view = render(<DeliveryPin initial={initial} saving={false} city="Pune" onHold={hold} />)
  return { getCurrentPosition, hold, view }
}

afterEach(() => vi.useRealTimers())

it('requests one fresh fix only after a click and requires review before replacing the fields', () => {
  const { getCurrentPosition, hold } = mock()
  expect(getCurrentPosition).not.toHaveBeenCalled()
  start()
  expect(getCurrentPosition).toHaveBeenCalledTimes(1)
  const [callback, , options] = getCurrentPosition.mock.calls[0]
  expect(options).toMatchObject({ maximumAge: 0, timeout: 12000, enableHighAccuracy: true })
  act(() => callback({ coords: { latitude: 18.5308, longitude: 73.8475, accuracy: 14.5 } }))
  expect(screen.getByRole('status')).toHaveTextContent('15 m')
  expect(screen.getByLabelText('Latitude')).toHaveValue(initial.lat)
  expect(hold).toHaveBeenLastCalledWith(true)
  fireEvent.click(screen.getByText('Use these coordinates'))
  expect(screen.getByLabelText('Latitude')).toHaveValue(18.5308)
  expect(screen.getByLabelText('Longitude')).toHaveValue(73.8475)
  expect(hold).toHaveBeenLastCalledWith(false)
})

it.each([[1, 'permission denied'], [2, 'could not find'], [3, 'timed out']] as const)(
  'handles position error %s without exposing the device message', (code, text) => {
    const { getCurrentPosition, hold } = mock()
    start()
    act(() => getCurrentPosition.mock.calls[0][1]({ code, message: 'sensitive device information' }))
    expect(screen.getByRole('status')).toHaveTextContent(text)
    expect(screen.queryByText(/sensitive device/)).toBeNull()
    expect(hold).toHaveBeenLastCalledWith(false)
    expect(screen.getByLabelText('Longitude')).toHaveValue(initial.lng)
    fireEvent.change(screen.getByLabelText('Latitude'), { target: { value: '18.5679' } })
    expect(screen.getByLabelText('Latitude')).toHaveValue(18.5679)
  },
)

it('keeps manual entry available without browser support and on insecure origins', () => {
  vi.stubGlobal('navigator', {})
  render(<DeliveryPin city="Pune" saving={false} onHold={vi.fn()} />)
  start()
  expect(screen.getByRole('status')).toHaveTextContent('does not support')
  vi.stubGlobal('isSecureContext', false)
  start()
  expect(screen.getByRole('status')).toHaveTextContent('HTTPS')
  expect(screen.getByLabelText('Longitude')).toBeEnabled()
})

it('discards inaccurate fixes and ignores invalid readings', () => {
  const { getCurrentPosition } = mock()
  start()
  act(() => getCurrentPosition.mock.calls[0][0]({ coords: { latitude: 0, longitude: 0, accuracy: 2200 } }))
  expect(screen.getByRole('status')).toHaveTextContent(/imprecise.*Outside/)
  fireEvent.click(screen.getByText('Discard reading'))
  start()
  act(() => getCurrentPosition.mock.calls[1][0]({ coords: { latitude: 200, longitude: 0 } }))
  expect(screen.getByRole('status')).toHaveTextContent('could not find')
  expect(screen.getByLabelText('Latitude')).toHaveValue(initial.lat)
})

it('rejects late callbacks after a manual edit, cancel, timeout or unmount', () => {
  vi.useFakeTimers()
  const { getCurrentPosition, hold, view } = mock()
  start()
  fireEvent.change(screen.getByLabelText('Latitude'), { target: { value: '18.5679' } })
  start()
  fireEvent.click(screen.getByText('Cancel lookup'))
  start()
  act(() => vi.advanceTimersByTime(20001))
  expect(screen.getByRole('status')).toHaveTextContent('timed out')
  const late = { coords: { latitude: 0, longitude: 0, accuracy: 5 } }
  for (const [success] of getCurrentPosition.mock.calls) act(() => success(late))
  expect(screen.queryByText('Use these coordinates')).toBeNull()
  expect(screen.getByLabelText('Latitude')).toHaveValue(18.5679)
  start()
  view.unmount()
  hold.mockClear()
  act(() => getCurrentPosition.mock.calls[3][0](late))
  expect(hold).not.toHaveBeenCalled()
})

it('warns about a manual pin outside the selected catalogue without guessing an address', () => {
  mock()
  expect(nearbyCity({ lat: '18.5913', lng: '73.7389' })).toBe('Pune')
  fireEvent.change(screen.getByLabelText('Latitude'), { target: { value: '0' } })
  expect(screen.getByRole('alert')).toHaveTextContent('outside all supported cities')
})
