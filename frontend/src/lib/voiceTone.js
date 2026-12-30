import { middle } from './middle'
import { hasSpeech, loudnessOf, RATE, SECONDS, toRate } from './tone'
import { ModelWorker } from './worker'

export { SECONDS }
const PLENTY = 0.3 // The share of a few seconds that has to be speech before its mood can be judged.
const FAR = 0.35 // Quieter than this share of their usual voice is someone else.
const PEAKS_KEPT = 60 // The last three minutes.

const softmax = (values) => {
  const top = Math.max(...values)
  const parts = values.map((v) => Math.exp(v - top))
  const sum = parts.reduce((s, v) => s + v, 0)
  return parts.map((v) => v / sum)
}

/** A trained layer: one row of weights and one offset for each outcome. Gives the share of each. */
export function weigh({ weights, offsets }, change) {
  return softmax(weights.map((row, i) => row.reduce((sum, w, j) => sum + w * change[j], offsets[i])))
}

/**
 * Reads a voice every few seconds: its tone, compared with how that person normally sounds, its melody and its "um"s.
 * OpenAI's Whisper (MIT licence) turns the sound into numbers, and layers trained by tools/voice read those.
 */
export class VoiceTone {
  static async open() {
    const [layers, model] = await Promise.all([
      fetch('/models/voice.json').then((response) => {
        if (!response.ok) throw new Error('The voice model could not be loaded.')
        return response.json()
      }),
      ModelWorker.open(() => new Worker(new URL('./voiceWorker.js', import.meta.url), { type: 'module' })),
    ])
    return new VoiceTone(layers, model)
  }

  constructor(layers, model) {
    this.layers = layers
    this.model = model
    this.ordinary = []
    this.peaks = []
  }

  get ready() {
    return this.ordinary.length >= 2
  }

  /** How loud this person usually gets. Everything they say counts, because a line read aloud is often louder than an answer. */
  get usual() {
    return this.peaks.length ? middle(this.peaks) : undefined
  }

  /** What was heard, or null when this person said nothing. Only with `plenty` of speech can its tone be judged. */
  async measure(samples, rate) {
    const signal = toRate(samples, rate).slice(-SECONDS * RATE)
    if (!hasSpeech(signal)) return null
    const { usual } = this
    const { peak, share } = loudnessOf(signal, usual)
    if (peak < FAR * (usual ?? 0)) return null
    this.peaks = [...this.peaks, peak].slice(-PEAKS_KEPT)
    return { ...(await this.model.run(signal)), plenty: share >= PLENTY }
  }

  /** Adds a few seconds of the person's ordinary voice. Returns true once there is enough to compare with. */
  async learn(samples, rate) {
    const heard = await this.measure(samples, rate)
    if (heard?.plenty) this.ordinary.push(heard.numbers)
    return this.ready
  }

  /**
   * Learns from a microphone while a line is read aloud. A few seconds with long gaps in them don't count, so it listens again
   * every second. Calls `onReady` once there is enough. Returns the function that stops it.
   */
  learnFrom(mic, onReady) {
    let wait = 0
    let busy = false
    let timer = null
    const stop = () => {
      clearInterval(timer)
      timer = null
    }
    timer = setInterval(async () => {
      wait -= 1
      const sound = !busy && wait <= 0 && mic.recent(SECONDS)
      if (!sound) return
      busy = true
      const known = this.ordinary.length
      const ready = await this.learn(sound, mic.rate).catch(() => false)
      busy = false
      if (this.ordinary.length > known) wait = SECONDS // The next ones have to be new words.
      if (!ready || !timer) return
      stop()
      onReady()
    }, 1000)
    return stop
  }

  /**
   * { ums: how many, melody: how far the pitch moves, reading: the four states, assured: 0 unsure to 1 assured }.
   * The last three are left out when there is too little speech for them. Null when nothing was said.
   */
  async read(samples, rate) {
    const heard = await this.measure(samples, rate)
    if (!heard) return null
    const { numbers, ums, melody, plenty } = heard
    if (!plenty) return { ums }
    const sound = { ums, ...(melody !== null && { melody }) }
    if (!this.ready) {
      this.ordinary.push(numbers) // Without a voice check, the opening of the first answer is the ordinary voice.
      return sound
    }
    const change = numbers.map((v, i) => v - this.ordinary.reduce((sum, o) => sum + o[i], 0) / this.ordinary.length)
    return { ...sound, reading: weigh(this.layers.mood, change), assured: weigh(this.layers.confidence, change)[1] }
  }

  close() {
    this.model.close()
  }
}
