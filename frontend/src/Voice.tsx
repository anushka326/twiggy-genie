import { useEffect, useRef, useState } from 'react'
import { Mic, Square, Volume2, X } from 'lucide-react'
import { base, member, safe } from './api'

type SpeechResult = {
  isFinal?: boolean
  0?: { transcript: string }
}
type Recognition = {
  lang: string
  interimResults: boolean
  continuous: boolean
  onresult?: (event: { resultIndex?: number; results: ArrayLike<SpeechResult> }) => void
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

export function speechChunks(text: string, maxLength = 180): string[] {
  const cleaned = spokenText(text)
    // Skip raw catalogue/tool IDs and technical shorthand so speech sounds natural.
    .replace(/\(\s*[RD]\d{3,4}\s*\)/gi, '')
    .replace(/₹\s*/g, 'rupees ')
    .replace(/\bETA\b/gi, 'estimated time')
    .replace(/(\d+)\s*min\b/gi, '$1 minutes')
    .replace(/\bspice\s*(\d)\s*\/\s*5\b/gi, 'spice level $1 out of 5')
    .replace(/[–—]/g, ', ')
    .replace(/[`*_#]/g, '')
    .replace(/[ \t]+/g, ' ')
    .replace(/\n{2,}/g, '. ')
    .trim()
  if (!cleaned) return []
  const parts = cleaned.split(/(?<=[.!?।])\s+|\n+/).map((p) => p.trim()).filter(Boolean)
  const chunks: string[] = []
  let current = ''
  for (const part of parts) {
    if (!current) {
      current = part
    } else if ((current + ' ' + part).length <= maxLength) {
      current += ' ' + part
    } else {
      chunks.push(current)
      current = part
    }
    while (current.length > maxLength) {
      const cut = current.lastIndexOf(' ', maxLength)
      const splitAt = cut > 40 ? cut : maxLength
      chunks.push(current.slice(0, splitAt).trim())
      current = current.slice(splitAt).trim()
    }
  }
  if (current) chunks.push(current)
  return chunks
}

export function useVoice(draft: string, setDraft: (s: string) => void) {
  const browser = window as SpeechWindow
  const Recognizer = browser.SpeechRecognition || browser.webkitSpeechRecognition
  const browserStt = !!Recognizer && window.isSecureContext !== false
  const canRecord = typeof MediaRecorder !== 'undefined' && !!navigator.mediaDevices?.getUserMedia
    && window.isSecureContext !== false
  const supported = browserStt || canRecord
  const synth = window.speechSynthesis
  const canSpeak = !!synth && typeof SpeechSynthesisUtterance !== 'undefined'
  const current = useRef<Recognition | null>(null)
  const recorder = useRef<MediaRecorder | null>(null)
  const streamRef = useRef<MediaStream | null>(null)
  const recordChunks = useRef<Blob[]>([])
  const cancelRecord = useRef(false)
  const timeout = useRef<number | undefined>(undefined)
  const utterance = useRef<SpeechSynthesisUtterance | null>(null)
  const queueRef = useRef<string[]>([])
  const playKeyRef = useRef('')
  const baseDraftRef = useRef('')
  const finalRef = useRef('')
  const [voices, setVoices] = useState<SpeechSynthesisVoice[]>(() => (canSpeak ? synth.getVoices() : []))
  const [lang, change] = useState<Lang>('en-IN')
  const [autoSpeak, setAutoSpeak] = useState(false)
  const [playing, setPlaying] = useState('')
  const [listening, setListening] = useState(false)
  const [transcribing, setTranscribing] = useState(false)
  const [notice, setNotice] = useState('')

  useEffect(() => {
    if (!canSpeak) return
    const loadVoices = () => setVoices(synth.getVoices())
    loadVoices()
    synth.addEventListener?.('voiceschanged', loadVoices)
    return () => synth.removeEventListener?.('voiceschanged', loadVoices)
  }, [canSpeak, synth])

  useEffect(() => () => {
    window.clearTimeout(timeout.current)
    const active = current.current
    current.current = null
    active?.abort()
    cancelRecord.current = true
    if (recorder.current && recorder.current.state !== 'inactive') recorder.current.stop()
    recorder.current = null
    streamRef.current?.getTracks().forEach((t) => t.stop())
    streamRef.current = null
    queueRef.current = []
    playKeyRef.current = ''
    if (utterance.current) {
      utterance.current = null
      synth.cancel()
    }
  }, [synth])

  function stopSpeaking() {
    queueRef.current = []
    playKeyRef.current = ''
    if (utterance.current) {
      utterance.current = null
      synth.cancel()
    }
    setPlaying('')
  }
  function speakNext(key: string, activeLang: Lang, selected: SpeechSynthesisVoice | undefined) {
    const next = queueRef.current.shift()
    if (!next || playKeyRef.current !== key) {
      utterance.current = null
      playKeyRef.current = ''
      setPlaying('')
      return
    }
    const speech = new SpeechSynthesisUtterance(next)
    speech.lang = activeLang
    if (selected) speech.voice = selected
    speech.onend = () => {
      if (utterance.current === speech) {
        utterance.current = null
        speakNext(key, activeLang, selected)
      }
    }
    speech.onerror = () => {
      if (utterance.current !== speech) return
      stopSpeaking()
      setNotice('Voice playback unavailable. The text is still here.')
    }
    utterance.current = speech
    try {
      synth.speak(speech)
    } catch {
      stopSpeaking()
      setNotice('Voice playback unavailable. The text is still here.')
    }
  }
  function speak(key: string, message: string) {
    const wasSame = key === playing
    stopSpeaking()
    if (!canSpeak || wasSame) return
    // Never let an active microphone capture Genie's own spoken response.
    if (current.current) finish('', true)
    if (recorder.current && recorder.current.state !== 'inactive') {
      cancelRecord.current = true
      recorder.current.stop()
    }
    const chunks = speechChunks(message)
    if (!chunks.length) return
    const list = voices.length ? voices : synth.getVoices()
    const selected = list.find((v) => v.lang.replace('_', '-') === lang) ||
      list.find((v) => v.lang.startsWith(lang.slice(0, 2)))
    const fallbackNote = list.length && !selected
      ? `No ${lang} voice installed in this browser; using default voice.`
      : ''
    playKeyRef.current = key
    queueRef.current = chunks
    setPlaying(key)
    setNotice(fallbackNote)
    speakNext(key, lang, selected)
  }

  function finish(message: string, cancelActive = true) {
    const active = current.current
    current.current = null
    window.clearTimeout(timeout.current)
    setListening(false)
    setNotice(message)
    if (cancelActive) active?.abort()
  }
  function stopRecordingTracks() {
    streamRef.current?.getTracks().forEach((t) => t.stop())
    streamRef.current = null
  }
  async function startWhisperFallback() {
    if (!canRecord || listening || transcribing) return
    stopSpeaking()
    cancelRecord.current = false
    recordChunks.current = []
    baseDraftRef.current = draft.trim()
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      streamRef.current = stream
      const mime = MediaRecorder.isTypeSupported?.('audio/webm') ? 'audio/webm' : ''
      const rec = mime ? new MediaRecorder(stream, { mimeType: mime }) : new MediaRecorder(stream)
      recorder.current = rec
      rec.ondataavailable = (ev) => {
        if (ev.data && ev.data.size > 0) recordChunks.current.push(ev.data)
      }
      rec.onstop = async () => {
        window.clearTimeout(timeout.current)
        recorder.current = null
        stopRecordingTracks()
        setListening(false)
        if (cancelRecord.current) {
          recordChunks.current = []
          setNotice('Recording cancelled.')
          return
        }
        const blob = new Blob(recordChunks.current, { type: rec.mimeType || 'audio/webm' })
        recordChunks.current = []
        if (!blob.size) {
          setNotice(issues['no-speech'])
          return
        }
        const token = member()
        if (!token) {
          setNotice('Sign in to use server transcription.')
          return
        }
        setTranscribing(true)
        setNotice('Transcribing…')
        try {
          const form = new FormData()
          form.append('file', blob, 'voice.webm')
          form.append('lang', lang)
          const res = await fetch(base + '/api/voice/transcribe', {
            method: 'POST',
            headers: { Authorization: 'Bearer ' + token },
            body: form,
          })
          const payload = await res.json().catch(() => null)
          if (!res.ok || !payload?.text) {
            setNotice(payload?.error?.message || 'Transcription unavailable. Please type instead.')
          } else {
            const merged = [baseDraftRef.current, String(payload.text).trim()].filter(Boolean).join(' ').trim()
            setDraft(merged.slice(0, 1800))
            setNotice('Check the transcript, edit it and press Send when ready.')
          }
        } catch {
          setNotice('Transcription service unavailable. Please type instead.')
        } finally {
          setTranscribing(false)
        }
      }
      setListening(true)
      setNotice('Recording… tap Stop to transcribe.')
      timeout.current = window.setTimeout(() => {
        if (recorder.current && recorder.current.state !== 'inactive') recorder.current.stop()
      }, 25000)
      rec.start()
    } catch {
      stopRecordingTracks()
      setListening(false)
      setNotice(issues['not-allowed'])
    }
  }
  function start() {
    if (listening || transcribing || current.current) return
    if (!browserStt || !Recognizer) {
      if (canRecord) void startWhisperFallback()
      return
    }
    stopSpeaking()
    try {
      const input = new Recognizer()
      input.lang = lang
      // Keep listening across natural pauses and accumulate all finalized segments (BUG-08).
      input.interimResults = true
      input.continuous = true
      baseDraftRef.current = draft.trim()
      finalRef.current = ''
      current.current = input
      input.onresult = (event) => {
        if (current.current !== input) return
        const finals: string[] = []
        const interims: string[] = []
        for (let i = 0; i < event.results.length; i++) {
          const seg = event.results[i]
          const text = (seg?.[0]?.transcript || '').trim()
          if (!text) continue
          // Treat segments without explicit isFinal=false as final for older/simple mocks.
          if (seg.isFinal === false) interims.push(text)
          else finals.push(text)
        }
        finalRef.current = finals.join(' ')
        const combined = [baseDraftRef.current, finalRef.current, interims.join(' ')]
          .filter(Boolean)
          .join(' ')
          .trim()
        if (combined.length > 1800) {
          finish('Transcript too long. Try a shorter sentence.')
          return
        }
        if (combined) {
          setDraft(combined)
          setNotice(interims.length ? 'Listening…' : 'Listening… tap Stop when finished.')
        }
      }
      input.onerror = ({ error }) => {
        if (current.current === input) finish(issues[error] || 'Voice input stopped. Try typing instead.')
      }
      input.onend = () => {
        if (current.current !== input) return
        const captured = finalRef.current.trim()
        if (captured) {
          const merged = [baseDraftRef.current, captured].filter(Boolean).join(' ').trim()
          if (merged.length <= 1800) setDraft(merged)
          finish('Check the transcript, edit it and press Send when ready.', false)
        } else {
          finish(issues['no-speech'], false)
        }
      }
      setNotice('Listening…')
      setListening(true)
      timeout.current = window.setTimeout(() => {
        if (finalRef.current.trim()) {
          const merged = [baseDraftRef.current, finalRef.current.trim()].filter(Boolean).join(' ').trim()
          setDraft(merged)
          finish('Check the transcript, edit it and press Send when ready.')
        } else {
          finish('Recording timed out. Try again.')
        }
      }, 20000)
      input.start()
    } catch {
      finish('Unable to start voice input. Check microphone permissions.')
    }
  }
  function stopActive() {
    if (recorder.current && recorder.current.state !== 'inactive') {
      recorder.current.stop()
    } else {
      current.current?.stop()
    }
  }
  function cancelActive() {
    if (recorder.current && recorder.current.state !== 'inactive') {
      cancelRecord.current = true
      recorder.current.stop()
      setDraft(baseDraftRef.current)
      return
    }
    setDraft(baseDraftRef.current)
    finish('Recording cancelled.')
  }
  function controls(disabled: boolean) {
    return (
      <div className="voice-controls">
        <button className="icon" type="button" disabled={disabled || transcribing || !supported}
          aria-label={listening ? 'Stop recording' : 'Start voice input'}
          onClick={() => listening ? stopActive() : start()}>
          {listening ? <Square size={16} /> : <Mic size={18} />}
        </button>
        {listening && <button className="icon" type="button" aria-label="Cancel recording"
          onClick={cancelActive}><X size={17} /></button>}
        {!listening && browserStt && canRecord && (
          <button className="icon" type="button" disabled={disabled || transcribing}
            aria-label="Record with Whisper" title="Record full sentence with Whisper"
            onClick={() => void startWhisperFallback()}>
            <Mic size={14} />+
          </button>
        )}
        {canSpeak && (
          <button className="icon" type="button" aria-pressed={autoSpeak}
            aria-label="Auto-speak replies"
            title={autoSpeak ? 'Auto-speak replies: On' : 'Auto-speak replies: Off'}
            onClick={() => { if (autoSpeak) stopSpeaking(); setAutoSpeak(!autoSpeak) }}>
            <Volume2 size={16} />
          </button>
        )}
        <select aria-label="Speech language" value={lang} disabled={listening || transcribing}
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
  return { listening: listening || transcribing, autoSpeak, speak, controls, speaker, notice: notice ||
    (!supported ? 'Voice input unavailable. You can still type.' : '') ||
    (!canSpeak ? 'Voice playback unavailable.' : '') }
}
