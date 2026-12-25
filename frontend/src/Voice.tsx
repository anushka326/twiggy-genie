import { useEffect, useRef, useState } from 'react'
import { Mic, Square, Volume2, X } from 'lucide-react'
import { safe } from './api'

type Recognition = {
  lang: string
  interimResults: boolean
  continuous: boolean
  onresult?: (event: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void
  onerror?: (event: { error: string }) => void
  onend?: () => void
  start(): void
  stop(): void
  abort(): void
}
type Constructor = new () => Recognition
type SpeechWindow = Window & { SpeechRecognition?: Constructor; webkitSpeechRecognition?: Constructor }
type Lang = 'en-IN' | 'hi-IN'

const issues: Record<string, string> = {
  'not-allowed': 'Microphone permission denied. Allow it in site settings or type instead.',
  'service-not-allowed': 'Voice input is blocked by the browser. Type instead.',
  'audio-capture': 'No microphone detected. Check your audio input.',
  'no-speech': 'No speech detected. Try again or type.',
  network: 'Speech service unavailable. Please type instead.',
  'language-not-supported': 'That speech language is unavailable. Try the other language.',
}

export function spokenText(text: string) {
  return safe(text)
    .replace(/\b(?:additional_)?confirmation_id\s*[:=]\s*["']?[\w-]+/gi, '[hidden]')
    .replace(/\b[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\b/gi, '')
    .replace(/\[hidden\]/g, '')
    .trim()
}

export function useVoice(draft: string, setDraft: (s: string) => void) {
  const browser = window as SpeechWindow
  const Recognizer = browser.SpeechRecognition || browser.webkitSpeechRecognition
  const supported = !!Recognizer && window.isSecureContext !== false
  const synth = window.speechSynthesis
  const canSpeak = !!synth && typeof SpeechSynthesisUtterance !== 'undefined'
  const current = useRef<Recognition | null>(null)
  const timeout = useRef<number | undefined>(undefined)
  const utterance = useRef<SpeechSynthesisUtterance | null>(null)
  const [lang, change] = useState<Lang>('en-IN')
  const [playing, setPlaying] = useState('')
  const [listening, setListening] = useState(false)
  const [notice, setNotice] = useState('')

  useEffect(() => () => {
    window.clearTimeout(timeout.current)
    const active = current.current
    current.current = null
    active?.abort()
    if (utterance.current) {
      utterance.current = null
      synth.cancel()
    }
  }, [synth])

  function stopSpeaking() {
    if (utterance.current) {
      utterance.current = null
      synth.cancel()
    }
    setPlaying('')
  }
  function speak(key: string, message: string) {
    stopSpeaking()
    if (!canSpeak || key === playing) return
    const text = spokenText(message)
    if (!text) return
    const speech = new SpeechSynthesisUtterance(text)
    speech.lang = lang
    const voices = synth.getVoices()
    const selected = voices.find((v) => v.lang.replace('_', '-') === lang) ||
      voices.find((v) => v.lang.startsWith(lang.slice(0, 2)))
    if (selected) speech.voice = selected
    speech.onend = () => {
      if (utterance.current === speech) {
        utterance.current = null
        setPlaying('')
      }
    }
    speech.onerror = () => {
      if (utterance.current !== speech) return
      stopSpeaking()
      setNotice('Voice playback unavailable. The text is still here.')
    }
    setPlaying(key)
    setNotice('')
    utterance.current = speech
    try {
      synth.speak(speech)
    } catch {
      stopSpeaking()
      setNotice('Voice playback unavailable. The text is still here.')
    }
  }

  function finish(message: string) {
    const active = current.current
    current.current = null
    window.clearTimeout(timeout.current)
    setListening(false)
    setNotice(message)
    active?.abort()
  }
  function start() {
    if (!supported || !Recognizer || current.current) return
    stopSpeaking()
    try {
      const input = new Recognizer()
      input.lang = lang
      input.interimResults = false
      input.continuous = false
      current.current = input
      input.onresult = (event) => {
        if (current.current !== input) return
        const transcript = Array.from(event.results, (r) => r[0]?.transcript || '').join(' ').trim()
        if (!transcript) return finish(issues['no-speech'])
        const combined = [draft.trim(), transcript].filter(Boolean).join(' ')
        if (combined.length > 1800) return finish('Transcript too long. Try a shorter sentence.')
        setDraft(combined)
        finish('Check the transcript, edit it and press Send when ready.')
      }
      input.onerror = ({ error }) => {
        if (current.current === input) finish(issues[error] || 'Voice input stopped. Try typing instead.')
      }
      input.onend = () => {
        if (current.current === input) finish(issues['no-speech'])
      }
      setNotice('Listening…')
      setListening(true)
      timeout.current = window.setTimeout(() => finish('Recording timed out. Try again.'), 20000)
      input.start()
    } catch {
      finish('Unable to start voice input. Check microphone permissions.')
    }
  }
  function controls(disabled: boolean) {
    return (
      <div className="voice-controls">
        <button className="icon" type="button" disabled={disabled || !supported}
          aria-label={listening ? 'Stop recording' : 'Start voice input'}
          onClick={() => listening ? current.current?.stop() : start()}>
          {listening ? <Square size={16} /> : <Mic size={18} />}
        </button>
        {listening && <button className="icon" type="button" aria-label="Cancel recording"
          onClick={() => finish('Recording cancelled.')}><X size={17} /></button>}
        <select aria-label="Speech language" value={lang} disabled={listening}
          onChange={(e) => { stopSpeaking(); change(e.target.value as Lang) }}>
          <option value="en-IN">EN</option>
          <option value="hi-IN">हिं</option>
        </select>
      </div>
    )
  }
  function speaker(key: string, message: string) {
    if (!canSpeak) return null
    const label = playing === key ? 'Stop speaking' : 'Speak response'
    return <button type="button" className="speak" disabled={listening}
      aria-label={label} title={label} onClick={() => speak(key, message)}>
      {playing === key ? <Square size={14} /> : <Volume2 size={15} />}
    </button>
  }
  return { listening, controls, speaker, notice: notice ||
    (!supported ? 'Voice input unavailable. You can still type.' : '') ||
    (!canSpeak ? 'Voice playback unavailable.' : '') }
}
