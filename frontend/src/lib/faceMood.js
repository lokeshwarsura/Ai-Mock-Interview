import { middle } from './middle'
import { ModelWorker } from './worker'

export const FACE_SIZE = 48 // The models learned from photos this small, so sharper ones would only confuse them.

/** The seven basic expressions, in the order the model and the server use. */
export const EMOTIONS = ['Neutral', 'Happy', 'Surprised', 'Sad', 'Angry', 'Disgusted', 'Afraid']

/** From the model's scores to a share for each expression. */
export function toShares(scores) {
  const top = Math.max(...scores)
  const parts = scores.map((v) => Math.exp(v - top))
  const sum = parts.reduce((s, v) => s + v, 0)
  return parts.map((v) => v / sum)
}

/** From the seven expressions to the four states: calm, upbeat, tense, low. */
export const toStates = ([neutral, happy, surprised, sad, angry, disgusted, afraid]) => [neutral, happy + surprised, angry + disgusted + afraid, sad]

/**
 * One expression out of the last few readings, oldest first. One frame, such as a blink, is easily misread, so a single
 * reading isn't enough. The newest counts most: a smile scores so high that in a plain average it hides what comes next.
 */
const WEIGHTS = [0.5, 0.3, 0.2]
export function recent(readings) {
  const weights = readings.map((_, i) => WEIGHTS[readings.length - 1 - i])
  const sum = weights.reduce((s, v) => s + v, 0)
  return readings[0].map((_, k) => readings.reduce((s, shares, i) => s + shares[k] * weights[i], 0) / sum)
}

/** Grey levels from RGBA pixels, which is what the model was trained on. */
export function toGrey(pixels) {
  const grey = new Float32Array(pixels.length / 4)
  for (let i = 0; i < grey.length; i++) grey[i] = 0.299 * pixels[4 * i] + 0.587 * pixels[4 * i + 1] + 0.114 * pixels[4 * i + 2]
  return grey
}

/** Enlarges a square grey picture smoothly, the same way as in training. */
export function enlarge(grey, from, to) {
  const out = new Float32Array(to * to)
  const at = Array.from({ length: to }, (_, i) => {
    const x = Math.min(from - 1, Math.max(0, ((i + 0.5) * from) / to - 0.5))
    const low = Math.floor(x)
    return [low, Math.min(from - 1, low + 1), x - low]
  })
  at.forEach(([top, bottom, v], y) =>
    at.forEach(([left, right, h], x) => {
      const upper = grey[top * from + left] * (1 - h) + grey[top * from + right] * h
      const lower = grey[bottom * from + left] * (1 - h) + grey[bottom * from + right] * h
      out[y * to + x] = upper * (1 - v) + lower * v
    }),
  )
  return out
}

/**
 * Facial expression recognition (FER) in the browser. Two models look at each face and their scores are added:
 * Microsoft's FER+ (MIT licence) and HSEmotion (Apache 2.0), with one last layer trained over both by tools/face.
 * The same layer also weighs MediaPipe's 52 small movements, such as the corners of the mouth going up.
 */
export class FaceMood {
  static async open() {
    const [layer, model] = await Promise.all([
      fetch('/models/face.json').then((response) => {
        if (!response.ok) throw new Error('The face model could not be loaded.')
        return response.json()
      }),
      ModelWorker.open(() => new Worker(new URL('./faceWorker.js', import.meta.url), { type: 'module' })),
    ])
    return new FaceMood(layer, model)
  }

  constructor(layer, model) {
    this.layer = layer
    this.model = model
  }

  /** Seven raw scores, from RGBA pixels of a face and its small movements by name. */
  async score(pixels, movements) {
    const scores = await this.model.run(pixels)
    const { names, weights } = this.layer
    return scores.map((v, i) => names.reduce((sum, name, j) => sum + (movements[name] ?? 0) * weights[i][j], v))
  }

  close() {
    this.model.close()
  }
}

const HAPPY = 1
const FACES_KEPT = WEIGHTS.length
const LOOKS_TO_KNOW = 4 // From here a usual face is better than none.
const LOOKS_KEPT = 500 // About five minutes, because the light and the way they sit can change.
const TRUST = 0.85 // How far their usual face counts. They may have been a little tense all the time.

/**
 * How one person's face usually looks. Many people look sad or stern when they feel nothing, above all when they read
 * a screen, so an expression is a change from their usual face. The more was seen of it, the better that is known, which
 * is why an answer is read at its end. Tested with tools/face/measure on people at their own laptops.
 */
export class UsualFace {
  /** `average` holds the scores of the average resting face. */
  constructor(average) {
    this.average = average
    this.seen = []
  }

  /** Remembers the scores of one look. A smile is not a resting face. */
  see(scores) {
    if (toShares(scores)[HAPPY] >= 0.5) return
    this.seen.push(scores)
    if (this.seen.length > LOOKS_KEPT) this.seen.shift()
  }

  /** Adds `emotions` and `reading` to every look that has scores. */
  read(looks) {
    const known = this.seen.length >= LOOKS_TO_KNOW
    const own = this.average.map((v, i) => (known ? TRUST * (middle(this.seen.map((scores) => scores[i])) - v) : 0))
    let last = []
    return looks.map((look) => {
      if (!look.facing) last = [] // What was on the face before it turned away says nothing about now.
      if (!look.scores) return look
      last = [...last, toShares(look.scores.map((v, i) => v - own[i]))].slice(-FACES_KEPT)
      const emotions = recent(last)
      return { ...look, emotions, reading: toStates(emotions) }
    })
  }
}
