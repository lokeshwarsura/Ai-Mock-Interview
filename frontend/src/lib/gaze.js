import { headOf } from './body'
import { middle } from './middle'

/** Works out which spot on the screen the eyes are on, from MediaPipe's numbers. No picture is needed here. */

const DEGREES = 180 / Math.PI
const BLINK = 0.5
const WIDEST = 60 // Degrees. Further round, the eyes can't be read any more.
const LEVEL = { side: 4.5, up: 36 } // What the eyes of most people read when they look straight ahead.
const DEPTH = 1.55 // MediaPipe expects a wider lens than webcams have, so the real distance is this much longer.
// Each eye: the iris, both corners, the upper and the lower lid.
const EYES = [
  [468, 33, 133, 159, 145],
  [473, 362, 263, 386, 374],
]

const CM = 0.0235 // The size of a pixel. Browsers don't tell, but laptops and monitors are within 15% of this.
const NEAR = 3 // centimetres past the edge of the screen that still count as the screen
const FAR = 0.12 // and this much more for every centimetre between that edge and the places that are known
const ABOVE = 0.8 // Most cameras sit in the middle, this far above the screen.
const LENS = 2 // centimetres more at the top, because the camera itself is the best place to look
const KEPT_MS = 10_000
const KNOWN_KEPT = 30
const WANDERING = 8 // centimetres
const READS_FROM = 600 // Milliseconds after something new appears: the eyes are there by now,
const READS_TO = 2400 // and still on its first line until then.
const FIRST_LINE = 620 // pixels
// How well the place they look at is known, in centimetres: when they start to read, when they click, and before either.
export const READING = { x: 3.6, y: 2.4 }
export const CLICKING = { x: 2.5, y: 2.7 }
const GUESS = { x: 5, y: 5 }

const mean = (values) => values.reduce((sum, v) => sum + v, 0) / values.length

/** How low the iris sits between the corners of an eye, and how far the lids are apart, as shares of the width of the eye. */
function eyeOf(points, aspect, [iris, left, right, top, bottom]) {
  const at = (i) => [points[i].x * aspect, points[i].y, points[i].z * aspect]
  const gap = (a, b) => Math.hypot(...at(a).map((v, i) => v - at(b)[i]))
  const width = gap(left, right)
  return { lift: ((points[left].y + points[right].y) / 2 - points[iris].y) / width, open: gap(top, bottom) / width }
}

/**
 * The point the eyes are on, in centimetres to the right of the camera and below it. Null while they are closed.
 * The weights come from 2,778 photos of 15 people who looked at known points on their own laptops, and the one for a
 * smile, which narrows the eyes, from recordings of 44 people. tools/face/measure has the numbers.
 */
export function pointOf(matrix, movements, points, aspect) {
  const m = movements
  if ((m.eyeBlinkLeft + m.eyeBlinkRight) / 2 > BLINK) return null
  const head = headOf(matrix)
  const turn = (m.eyeLookOutLeft - m.eyeLookInLeft + m.eyeLookInRight - m.eyeLookOutRight) / 2
  const raised = (m.eyeLookUpLeft + m.eyeLookUpRight - m.eyeLookDownLeft - m.eyeLookDownRight) / 2
  const smile = (m.mouthSmileLeft + m.mouthSmileRight) / 2
  const eyes = EYES.map((eye) => eyeOf(points, aspect, eye))
  const side = 1.3 * head.side + 40 * turn - LEVEL.side
  const up = 0.8 * head.up + 16 * raised + 130 * mean(eyes.map((e) => e.lift)) + 69 * mean(eyes.map((e) => e.open)) + 5 * smile - LEVEL.up
  const reach = (angle) => DEPTH * Math.abs(matrix[14]) * Math.tan(Math.max(-WIDEST, Math.min(WIDEST, angle)) / DEGREES)
  // The camera looks back at them, so their left is on the right of its picture.
  return { x: -(matrix[12] + reach(side)), y: -(matrix[13] + reach(up)) }
}

/** From a place in the page to a place on the screen, both in pixels. The browser's own bars are taken to be at the top. */
export function onScreen({ x, y }, page = window) {
  const zoom = page.outerWidth && page.innerWidth ? page.outerWidth / page.innerWidth : 1
  const bars = Math.max(0, page.outerHeight - page.innerHeight * zoom)
  return { x: page.screenX + x * zoom - (page.screen.availLeft ?? 0), y: page.screenY + bars + y * zoom - (page.screen.availTop ?? 0) }
}

/** The value most of these agree on. Each has its own uncertainty, and one far from the rest hardly counts. */
function agree(guesses) {
  let weights = guesses.map(({ sure }) => 1 / sure ** 2)
  let value
  for (let i = 0; i < 12; i++) {
    const sum = weights.reduce((s, w) => s + w, 0)
    value = guesses.reduce((s, g, k) => s + g.value * weights[k], 0) / sum
    const now = value
    weights = guesses.map((g) => 1 / (g.sure ** 2 + (g.value - now) ** 2))
  }
  return value
}

/**
 * Knows where the screen is for this person, at this camera. It learns that while they use the page, from moments when it
 * is clear what they look at: a question they start to read, or a button they click.
 */
export class GazeMap {
  constructor() {
    this.looks = []
    this.known = []
  }

  see(point, at) {
    this.looks = [...this.looks.filter((l) => at - l.at < KEPT_MS), { ...point, at }]
  }

  /** They looked at `place`, in pixels on the screen, between two times. False when their eyes weren't seen well enough then. */
  learn(place, sure, from, to) {
    const seen = this.looks.filter((l) => l.at >= from && l.at <= to)
    if (seen.length < 2) return false
    const [x, y] = [middle(seen.map((l) => l.x)), middle(seen.map((l) => l.y))]
    if (middle(seen.map((l) => Math.hypot(l.x - x, l.y - y))) > WANDERING) return false
    this.known = [...this.known, { place: { x: place.x * CM, y: place.y * CM }, x, y, sure }].slice(-KNOWN_KEPT)
    return true
  }

  /** They click here now, and people look at what they click. */
  clicked({ screenX, screenY }, page = window) {
    const now = performance.now()
    return this.learn({ x: screenX - (page.screen.availLeft ?? 0), y: screenY - (page.screen.availTop ?? 0) }, CLICKING, now - 1000, now)
  }

  /** They have just been given something to read, so for a moment their eyes are on its first line. Returns the way to stop. */
  reading(element, page = window) {
    const from = performance.now()
    const timer = setTimeout(() => {
      const box = element.getBoundingClientRect()
      if (box.top < 0 || box.top > page.innerHeight) return
      const line = parseFloat(page.getComputedStyle(element).lineHeight) || box.height
      const place = { x: box.left + Math.min(box.width, FIRST_LINE) / 2, y: box.top + Math.min(box.height, line) / 2 }
      this.learn(onScreen(place, page), READING, from + READS_FROM, from + READS_TO)
    }, READS_TO)
    return () => clearTimeout(timer)
  }

  /** The upper left corner of the screen, as seen from the camera. */
  corner({ width }) {
    const find = (axis, usual) => agree([{ value: usual, sure: GUESS[axis] }, ...this.known.map((k) => ({ value: k[axis] - k.place[axis], sure: k.sure[axis] }))])
    return { x: find('x', (-width * CM) / 2), y: find('y', ABOVE) }
  }

  /** For each point, 'contact' when it is on the screen, else 'down' or 'away'. Null where the eyes weren't seen. */
  label(points, screen = window.screen) {
    const corner = this.corner(screen)
    const size = { x: screen.width * CM, y: screen.height * CM }
    const centre = (axis) => (this.known.length ? mean(this.known.map((k) => k.place[axis])) : size[axis] / 2)
    const [cx, cy] = [centre('x'), centre('y')]
    // The size of the screen is a guess, so an edge is less certain the further it is from the places that are known.
    const slack = (edge, known) => NEAR + FAR * Math.abs(edge - known)
    const seen = points.map((p, i) => ({ p, i })).filter(({ p }) => p)
    const labels = points.map(() => null)
    seen.forEach(({ i }, n) => {
      // The middle of three looks: half a blink, or one bad frame, reads like a glance down.
      const three = seen.slice(Math.max(0, n - 1), n + 2).map(({ p }) => p)
      const [x, y] = [middle(three.map((p) => p.x)) - corner.x, middle(three.map((p) => p.y)) - corner.y]
      const beside = Math.max(-x - slack(0, cx), x - size.x - slack(size.x, cx))
      const above = -y - slack(0, cy) - LENS
      const below = y - size.y - slack(size.y, cy)
      labels[i] = Math.max(beside, above, below) <= 0 ? 'contact' : below > Math.max(beside, above) ? 'down' : 'away'
    })
    return labels
  }
}
