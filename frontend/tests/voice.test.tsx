import { act, fireEvent, render, screen } from '@testing-library/react'
import { expect, it, vi } from 'vitest'
import { useState } from 'react'
import { spokenText, speechChunks, useVoice } from '../src/Voice'
import { toTurn } from '../src/ChatParts'
import { mealSuggestion } from '../src/meals'
import type { Prompt } from '../src/types'

class Recognition {
  static active: Recognition
  lang = ''
  onresult?: (e: { results: { transcript: string }[][] }) => void
  onerror?: (e: { error: string }) => void
  onend?: () => void
  abort = vi.fn()
  stop = vi.fn()
  start() { Recognition.active = this }
  say(transcript: string) {
    this.onresult?.({ results: [[{ transcript }]] })
    this.onend?.()
  }
}
const send = vi.fn()
function Composer() {
  const [value, setValue] = useState('')
  const voice = useVoice(value, setValue)
  return (
    <form onSubmit={(e) => { e.preventDefault(); send(value) }}>
      <textarea value={value} onChange={(e) => setValue(e.target.value)} />
      {voice.controls(false)}
      {voice.speaker('first', 'Cart has two idlis.')}
      {voice.speaker('second', 'No items.')}
      <span>{voice.notice}</span>
      <button disabled={voice.listening}>Send</button>
    </form>
  )
}
function start() {
  fireEvent.click(screen.getByLabelText('Start voice input'))
  return Recognition.active
}

it('keeps text input usable when recognition is absent', () => {
  render(<Composer />)
  expect(screen.getByLabelText('Start voice input')).toBeDisabled()
  expect(screen.getByText(/Voice input unavailable/)).toBeVisible()
  expect(screen.getByRole('textbox')).toBeEnabled()
})

it.each(['SpeechRecognition', 'webkitSpeechRecognition'])('uses %s only when tapped and waits for Send', (key) => {
  send.mockClear()
  vi.stubGlobal(key, Recognition)
  render(<Composer />)
  fireEvent.change(screen.getByLabelText('Speech language'), { target: { value: 'hi-IN' } })
  const input = start()
  expect(input.lang).toBe('hi-IN')
  expect(screen.getByText('Listening…')).toBeVisible()
  fireEvent.click(screen.getByLabelText('Stop recording'))
  expect(input.stop).toHaveBeenCalled()
  act(() => input.say('haan'))
  expect(screen.getByRole('textbox')).toHaveValue('haan')
  expect(send).not.toHaveBeenCalled()
  fireEvent.change(screen.getByRole('textbox'), { target: { value: 'Cart mein kya hai?' } })
  fireEvent.click(screen.getByText('Send'))
  expect(send).toHaveBeenCalledExactlyOnceWith('Cart mein kya hai?')
})

it.each([
  ['not-allowed', /permission denied/],
  ['audio-capture', /No microphone/],
  ['network', /Speech service unavailable/],
  ['no-speech', /No speech detected/],
] as const)('reports %s and preserves the draft', (error, label) => {
  vi.stubGlobal('SpeechRecognition', Recognition)
  render(<Composer />)
  fireEvent.change(screen.getByRole('textbox'), { target: { value: 'keep me' } })
  const input = start()
  act(() => input.onerror?.({ error }))
  expect(screen.getByText(label)).toBeVisible()
  expect(screen.getByRole('textbox')).toHaveValue('keep me')
})

it('rejects late results after cancellation and unmount', () => {
  vi.stubGlobal('SpeechRecognition', Recognition)
  const { unmount } = render(<Composer />)
  const a = start()
  fireEvent.click(screen.getByLabelText('Cancel recording'))
  act(() => a.say('yes'))
  expect(screen.getByRole('textbox')).toHaveValue('')
  const b = start()
  unmount()
  expect(b.abort).toHaveBeenCalled()
})

it('bounds microphone access', () => {
  vi.useFakeTimers()
  try {
    vi.stubGlobal('SpeechRecognition', Recognition)
    render(<Composer />)
    const input = start()
    act(() => vi.advanceTimersByTime(20000))
    expect(input.abort).toHaveBeenCalled()
    expect(screen.getByText(/timed out/)).toBeVisible()
  } finally {
    vi.useRealTimers()
  }
})

it('reads visible assistant text on demand, stops playback on switch, stop and exit', () => {
  const synth = { speak: vi.fn(), cancel: vi.fn(), getVoices: () => [{ lang: 'hi-IN' }] }
  vi.stubGlobal('speechSynthesis', synth)
  vi.stubGlobal('SpeechSynthesisUtterance', class {
    text: string
    constructor(text: string) { this.text = text }
  })
  const { unmount } = render(<Composer />)
  expect(synth.speak).not.toHaveBeenCalled()
  fireEvent.change(screen.getByLabelText('Speech language'), { target: { value: 'hi-IN' } })
  fireEvent.click(screen.getAllByLabelText('Speak response')[0])
  expect(synth.speak.mock.calls[0][0]).toMatchObject({ text: 'Cart has two idlis.', lang: 'hi-IN' })
  fireEvent.click(screen.getByLabelText('Speak response'))
  expect(synth.cancel).toHaveBeenCalledTimes(1)
  fireEvent.click(screen.getByLabelText('Stop speaking'))
  expect(synth.cancel).toHaveBeenCalledTimes(2)
  fireEvent.click(screen.getAllByLabelText('Speak response')[0])
  unmount()
  expect(synth.cancel).toHaveBeenCalledTimes(3)
  expect(spokenText('Total ₹100 Bearer private confirmation_id=secret')).toBe('Total ₹100')
})

it('only binds an exact assent to a current public prompt', () => {
  const p = { expires_at: new Date(Date.now() + 10000).toISOString(), prompt_id: 'current' } as Prompt
  for (const yes of ['Haan', 'हाँ', 'haan, confirm karo']) {
    expect(toTurn(yes, p, 'user-event').reply_to_prompt_id).toBe('current')
  }
  for (const phrase of ['haan?', 'nahi', 'haan lekin', 'haan nahi']) {
    expect(toTurn(phrase, p, 'user-event').reply_to_prompt_id).toBeUndefined()
  }
})

it.each([
  ['23:29', 'dinner'], ['23:30', 'breakfast'], ['06:29', 'breakfast'], ['06:30', 'lunch'],
  ['10:29', 'lunch'], ['10:30', 'snacks'], ['13:29', 'snacks'], ['13:30', 'dinner'],
])('maps UTC %s to India meal period %s', (time, name) => {
  expect(mealSuggestion(new Date('2026-12-24T' + time + ':00Z'))).toContain(name)
})

it('accumulates multi-event interim and final speech without aborting after one word (BUG-08)', () => {
  class ContinuousRecognition {
    static active: ContinuousRecognition
    lang = ''
    continuous = false
    interimResults = false
    onresult?: (e: { results: { isFinal?: boolean; 0: { transcript: string } }[] }) => void
    onend?: () => void
    abort = vi.fn()
    stop = vi.fn(() => { this.onend?.() })
    start() { ContinuousRecognition.active = this }
  }
  send.mockClear()
  vi.stubGlobal('SpeechRecognition', ContinuousRecognition)
  render(<Composer />)
  fireEvent.click(screen.getByLabelText('Start voice input'))
  const rec = ContinuousRecognition.active
  expect(rec.continuous).toBe(true)
  expect(rec.interimResults).toBe(true)

  act(() => rec.onresult?.({ results: [{ isFinal: false, 0: { transcript: 'Suggest' } }] }))
  expect(rec.abort).not.toHaveBeenCalled()
  expect(screen.getByRole('textbox')).toHaveValue('Suggest')

  act(() => rec.onresult?.({
    results: [
      { isFinal: true, 0: { transcript: 'Suggest some spicy' } },
      { isFinal: false, 0: { transcript: 'vegetarian' } },
    ],
  }))
  expect(rec.abort).not.toHaveBeenCalled()
  expect(screen.getByRole('textbox')).toHaveValue('Suggest some spicy vegetarian')

  act(() => rec.onresult?.({
    results: [
      { isFinal: true, 0: { transcript: 'Suggest some spicy' } },
      { isFinal: true, 0: { transcript: 'vegetarian dishes under ₹250.' } },
    ],
  }))
  expect(rec.abort).not.toHaveBeenCalled()
  fireEvent.click(screen.getByLabelText('Stop recording'))
  expect(screen.getByRole('textbox')).toHaveValue('Suggest some spicy vegetarian dishes under ₹250.')
  expect(send).not.toHaveBeenCalled()
})

it('formats natural spoken text, strips internal IDs, and chunks long responses for TTS', () => {
  const sample = '1. Mutton Biryani (D1226) at Spice House (R068) – ₹184, 21 min, spice 4/5.'
  const chunks = speechChunks(sample)
  expect(chunks.join(' ')).not.toContain('D1226')
  expect(chunks.join(' ')).not.toContain('R068')
  expect(chunks.join(' ')).toContain('rupees 184')
  expect(chunks.join(' ')).toContain('21 minutes')
  expect(chunks.join(' ')).toContain('spice level 4 out of 5')

  const longMsg = Array.from({ length: 8 }, (_, i) => `Sentence number ${i + 1} has fresh food options.`).join(' ')
  const split = speechChunks(longMsg, 120)
  expect(split.length).toBeGreaterThan(2)
  expect(split.every((c) => c.length <= 120)).toBe(true)
})

it('loads async voices via voiceschanged and speaks chunk queue sequentially', () => {
  let listener: (() => void) | undefined
  let currentVoices: { lang: string }[] = []
  const spoken: { text: string; lang: string; onend?: () => void }[] = []
  const synth = {
    speak: vi.fn((u) => { spoken.push(u) }),
    cancel: vi.fn(),
    getVoices: () => currentVoices,
    addEventListener: vi.fn((ev: string, fn: () => void) => { if (ev === 'voiceschanged') listener = fn }),
    removeEventListener: vi.fn(),
  }
  vi.stubGlobal('speechSynthesis', synth)
  vi.stubGlobal('SpeechSynthesisUtterance', class {
    text: string
    lang = ''
    onend?: () => void
    onerror?: () => void
    constructor(text: string) { this.text = text }
  })
  render(<Composer />)
  expect(synth.addEventListener).toHaveBeenCalledWith('voiceschanged', expect.any(Function))
  currentVoices = [{ lang: 'en-IN' }, { lang: 'hi-IN' }]
  act(() => { listener?.() })
  fireEvent.change(screen.getByLabelText('Speech language'), { target: { value: 'hi-IN' } })
  fireEvent.click(screen.getAllByLabelText('Speak response')[0])
  expect(spoken).toHaveLength(1)
  expect(spoken[0].lang).toBe('hi-IN')
  expect(spoken[0].text).toBe('Cart has two idlis.')
  act(() => { spoken[0].onend?.() })
  expect(screen.getAllByLabelText('Speak response')).toHaveLength(2)
})
