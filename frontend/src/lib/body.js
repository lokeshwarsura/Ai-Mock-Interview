import { middle } from './middle'

/** Reads the head, hands and posture from MediaPipe's numbers. No picture is needed here. */

const DEGREES = 180 / Math.PI
const FACING = 25
const SEEN = 0.6 // How visible the shoulders must be.
const AT_FACE = 0.05 // widths of the face that a finger may be outside it, for hands at an ear
const GESTURE = 0.12 // shoulder widths a hand moves between two looks
const SWAY = 0.12
const LEAN_DEGREES = 12
const MIN_LOOKS = 5

const mean = (values) => values.reduce((sum, v) => sum + v, 0) / values.length

/** Head direction in degrees from MediaPipe's column-major 4x4 face matrix. Positive is the person's left, and up. */
export function headOf(matrix) {
  const [x, y, z] = [matrix[8], matrix[9], matrix[10]]
  return { side: Math.atan2(x, z) * DEGREES, up: Math.atan2(y, Math.hypot(x, z)) * DEGREES }
}

export const isFacing = (head) => Math.abs(head.side) <= FACING && Math.abs(head.up) <= FACING

/** The shoulders, in heights of the picture, from MediaPipe's 33 body points. Null when they can't be seen. */
export function bodyOf(points, aspect = 4 / 3) {
  const at = (i) => ({ x: points[i].x * aspect, y: points[i].y, seen: (points[i].visibility ?? 1) >= SEEN })
  const [left, right] = [at(11), at(12)]
  const width = Math.hypot(left.x - right.x, left.y - right.y)
  if (!left.seen || !right.seen || width < 0.1) return null
  return { width, middle: (left.x + right.x) / 2, lean: Math.abs(Math.atan((left.y - right.y) / (left.x - right.x)) * DEGREES) }
}

/**
 * The middle of each hand, how far it is from the edge of the picture, and whether it touches the face, from MediaPipe's
 * 21 points for a hand. The body points can't be used for this: close to a laptop the elbows are out of the picture, and
 * then they miss hands that are in full view. `face` is its box, if there is one, in shares of the picture.
 */
export function handsOf(found, face, aspect = 4 / 3) {
  const outside = (p) => Math.max((face.left - p.x) * aspect, (p.x - face.left - face.width) * aspect, face.top - p.y, p.y - face.top - face.height)
  return found.map((points) => {
    const [x, y] = [mean(points.map((p) => p.x)) * aspect, mean(points.map((p) => p.y))]
    return { x, y, edge: Math.min(x, aspect - x, 1 - y), touching: Boolean(face) && points.some((p) => outside(p) < AT_FACE * face.width * aspect) }
  })
}

/**
 * Did a hand move between two looks? One that is only in one of them came from the nearest edge, or left by it. Half that
 * way counts, because a hand resting on the edge is found in one look and not in the next.
 */
function moved(before, now, width) {
  const step = (hand, others) => Math.min(hand.edge / 2, ...others.map((o) => Math.hypot(hand.x - o.x, hand.y - o.y)))
  return [...now.map((h) => step(h, before)), ...before.map((h) => step(h, now))].some((s) => s > GESTURE * width)
}

/** Body language over one answer, as shares of its looks. Null when there are too few. `gestures` is null when no hand was ever in view. */
export function summariseBody(looks) {
  const bodies = looks.map((l) => l.body).filter(Boolean)
  const hands = looks.map((l) => l.hands).filter(Boolean)
  if (Math.min(bodies.length, hands.length) < MIN_LOOKS) return null
  const share = (list, test) => list.filter(test).length / list.length
  // Measured by their usual width. By the width of each look, everything would seem to move whenever they lean in.
  const width = middle(bodies.map((b) => b.width))
  const place = middle(bodies.map((b) => b.middle))
  return {
    looks: bodies.length,
    gestures: hands.some((h) => h.length) ? share(hands.slice(1), (h, i) => moved(hands[i], h, width)) : null,
    touching_face: share(hands, (h) => h.some((one) => one.touching)),
    swaying: share(bodies, (b) => Math.abs(b.middle - place) > SWAY * width),
    slumped: share(bodies, (b) => b.lean > LEAN_DEGREES),
  }
}
