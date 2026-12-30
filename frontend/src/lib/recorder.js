import { summariseBody } from './body'
import { summariseCamera } from './camera'
import { EMOTIONS } from './faceMood'
import { analyseLevels } from './pauses'
import { startDictation } from './speech'
import { buildTimeline } from './states'
import { TurnTaker } from './turns'
import { SECONDS } from './voiceTone'

const SAMPLE_MS = 50
const LISTEN_EVERY = (SECONDS * 1000) / SAMPLE_MS
const METHOD = 2 // Tells the server how these readings were made. The ones before were less reliable.

/** How often each expression was the clearest one. */
function countExpressions(looks) {
  const seen = looks.filter((l) => l.emotions).map((l) => l.emotions.indexOf(Math.max(...l.emotions)))
  return seen.length ? { expressions: EMOTIONS.map((_, i) => seen.filter((s) => s === i).length) } : {}
}

/** The expression and the eyes in every look, judged with all that the camera knows about this person by the end of the answer. */
function judge(looks, camera) {
  const places = camera?.gaze?.label(looks.map((l) => l.point)) ?? []
  const count = (place) => places.filter((p) => p === place).length
  const eyes = { contact: count('contact'), down: count('down'), away: count('away') }
  const faces = camera?.face?.read(looks) ?? looks
  return { looks: faces.map((l, i) => ({ ...l, looking: places[i] })), ...(places.some(Boolean) && { eyes }) }
}

/** The face alone, for typed answers: someone who types looks down at the keys, so their eyes and hands say nothing. */
export function readFaces(looks, camera) {
  const faces = (camera?.face?.read(looks) ?? looks).filter((l) => l.emotions).map(({ t, reading, emotions }) => ({ t, reading, emotions }))
  return faces.length ? { method: METHOD, timeline: buildTimeline([], faces, SECONDS), ...countExpressions(faces) } : {}
}

/** Records one answer: the words, the timing, and the voice, face, eyes and body while it was given. */
export class AnswerRecorder {
  constructor({ mic, camera, tone, onText, onSeconds, onFatal, onTurn, habit }) {
    Object.assign(this, { mic, camera, tone, onText, onSeconds, onFatal, onTurn })
    this.heard = ''
    this.earlierSeconds = 0
    this.samples = []
    this.looks = []
    this.voice = []
    this.turns = new TurnTaker(habit)
  }

  seconds() {
    return this.earlierSeconds + (this.resumedAt ? (performance.now() - this.resumedAt) / 1000 : 0)
  }

  listen() {
    const before = this.heard
    this.dictation = startDictation({
      onText: (text) => {
        this.heard = [before, text].filter(Boolean).join(' ')
        this.onText(this.heard)
      },
      onFatal: this.onFatal,
    })
    this.resumedAt = performance.now()
    this.turn = 0
    this.turns.begin(this.seconds(), before)
    this.stopWatching = this.camera?.watch((look) => this.looks.push({ t: this.seconds(), ...look }))
    this.timer = setInterval(() => this.sample(), SAMPLE_MS)
  }

  sample() {
    const t = this.seconds()
    const level = this.mic.level()
    this.turn += 1
    this.samples.push({ t, level })
    if (this.tone && this.turn % LISTEN_EVERY === 0) {
      const sound = this.mic.recent(SECONDS)
      if (sound) this.reading = this.readVoice(sound, Math.max(0, t - SECONDS))
    }
    this.onSeconds(Math.floor(t))
    const event = this.resumedAt && this.turns.update(t, level, this.heard)
    if (event) this.onTurn?.(event)
  }

  async readVoice(sound, t) {
    const heard = await this.tone.read(sound, this.mic.rate).catch(() => null) // One missed reading doesn't matter.
    if (heard) this.voice.push({ t, ...heard })
  }

  async pause() {
    this.earlierSeconds = this.seconds()
    this.resumedAt = null
    clearInterval(this.timer)
    this.stopWatching?.()
    await this.dictation?.stop()
    this.dictation = null
  }

  async finish() {
    await this.pause()
    await this.reading // The last reading may still be on its way.
    const levels = analyseLevels(this.samples)
    const { looks, eyes } = judge(this.looks, this.camera)
    return {
      method: METHOD,
      transcript: this.heard,
      spoken_text: this.heard,
      seconds: levels && levels.seconds > 0 ? levels.seconds : this.earlierSeconds,
      pauses: levels ? levels.pauses : null,
      longest_pause: levels ? levels.longest : null,
      sounded: levels ? levels.sounded : null,
      ums: this.voice.length ? this.voice.reduce((sum, r) => sum + r.ums, 0) : null,
      timeline: buildTimeline(this.voice, looks, SECONDS),
      eyes: eyes ?? null,
      ...countExpressions(looks),
      body: summariseBody(this.looks),
      ...summariseCamera(this.looks),
    }
  }

  cancel() {
    this.cancelled = true
    clearInterval(this.timer)
    this.stopWatching?.()
    this.dictation?.cancel()
    this.dictation = null
  }
}
