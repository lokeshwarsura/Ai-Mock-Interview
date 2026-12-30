import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { CLICKING, GazeMap, onScreen, pointOf, READING } from './gaze'

const matrix = (side, up, [x, y, z] = [0, 0, 40]) => {
  const [a, b] = [side, up].map((d) => (d * Math.PI) / 180)
  return [1, 0, 0, 0, 0, 1, 0, 0, Math.sin(a) * Math.cos(b), Math.sin(b), Math.cos(a) * Math.cos(b), 0, x, y, -z, 1]
}
const movements = (extra = {}) => ({
  eyeBlinkLeft: 0, eyeBlinkRight: 0, eyeLookOutLeft: 0, eyeLookInLeft: 0, eyeLookInRight: 0, eyeLookOutRight: 0,
  eyeLookUpLeft: 0, eyeLookUpRight: 0, eyeLookDownLeft: 0, eyeLookDownRight: 0, mouthSmileLeft: 0, mouthSmileRight: 0, ...extra,
})
/** A face whose irises sit `drop` below the corners of the eyes, with the lids `open`. Both are shares of the width of an eye. */
function face(drop = 0, open = 0.35, aspect = 4 / 3) {
  const points = Array.from({ length: 478 }, () => ({ x: 0.5, y: 0.5, z: 0 }))
  const wide = 0.06
  for (const [iris, left, right, top, bottom, x] of [[468, 33, 133, 159, 145, 0.42], [473, 362, 263, 386, 374, 0.58]]) {
    points[left] = { x: x - wide / 2 / aspect, y: 0.4, z: 0 }
    points[right] = { x: x + wide / 2 / aspect, y: 0.4, z: 0 }
    points[iris] = { x, y: 0.4 + drop * wide, z: 0 }
    points[top] = { x, y: 0.4 - (open * wide) / 2, z: 0 }
    points[bottom] = { x, y: 0.4 + (open * wide) / 2, z: 0 }
  }
  return points
}
const read = (m, moves, points = face()) => pointOf(m, movements(moves), points, 4 / 3)

describe('the point the eyes are on', () => {
  it('moves with the head, the eyes and the seat', () => {
    const ahead = read(matrix(0, 0))
    expect(read(matrix(10, 0)).x).toBeLessThan(ahead.x - 8) // Turned to their own left, which is the left of the screen.
    expect(read(matrix(0, 0), { eyeLookOutLeft: 0.5, eyeLookInRight: 0.5 }).x).toBeLessThan(ahead.x - 10)
    expect(read(matrix(0, -10)).y).toBeGreaterThan(ahead.y + 5)
    expect(read(matrix(0, 0), {}, face(0.05)).y).toBeGreaterThan(ahead.y + 4) // The irises are lower.
    expect(read(matrix(0, 0, [-6, 0, 40])).x).toBeCloseTo(ahead.x + 6) // They moved over, and look as straight ahead as before.
  })
  it('is unknown while the eyes are closed', () => {
    expect(read(matrix(0, 0), { eyeBlinkLeft: 0.9, eyeBlinkRight: 0.8 })).toBeNull()
  })
  it('is not lowered by a smile, which narrows the eyes', () => {
    const drop = read(matrix(0, 0), { mouthSmileLeft: 0.9, mouthSmileRight: 0.9 }, face(0, 0.3)).y - read(matrix(0, 0)).y
    expect(Math.abs(drop)).toBeLessThan(2)
  })
})

const SCREEN = { width: 1536, height: 864 }
const HEADING = { x: 330, y: 210 }
const BUTTON = { x: 190, y: 640 }

/** Someone whose eyes read a little off, at a screen with its camera somewhere. Places are in pixels, points in centimetres. */
function person({ camera = { x: 768, y: -30 }, off = { x: 2, y: -3 }, cm = 0.0225 } = {}) {
  const map = new GazeMap()
  let now = 0
  const at = (place) => ({ x: (place.x - camera.x) * cm + off.x, y: (place.y - camera.y) * cm + off.y })
  return {
    map,
    at,
    looks(place, sure = CLICKING, really = place) {
      const from = now
      for (let i = 0; i < 4; i++) map.see(at(really), (now += 300))
      return map.learn(place, sure, from, now)
    },
    label: (...places) => map.label(places.map((p) => p && at(p)), SCREEN),
  }
}
/** Three looks at each place, because a single odd one doesn't count. */
const thrice = (...places) => places.flatMap((p) => [p, p, p])

describe('looking at the screen or away from it', () => {
  it('counts every part of the screen, not only where the question is', () => {
    const someone = person()
    someone.looks(HEADING, READING)
    someone.looks(BUTTON)
    const places = [HEADING, BUTTON, { x: 760, y: 10 }, { x: 1500, y: 300 }, { x: 20, y: 850 }, { x: 1500, y: 850 }]
    expect(someone.label(...thrice(...places))).toEqual(Array(18).fill('contact'))
  })
  it('notices the desk, a second screen and the ceiling', () => {
    const someone = person()
    someone.looks(HEADING, READING)
    someone.looks(BUTTON)
    expect(someone.label(...thrice({ x: 700, y: 1300 }))).toEqual(['down', 'down', 'down'])
    expect(someone.label(...thrice({ x: 2300, y: 400 }))).toEqual(['away', 'away', 'away'])
    expect(someone.label(...thrice({ x: -600, y: 400 }))).toEqual(['away', 'away', 'away'])
    expect(someone.label(...thrice({ x: 700, y: -500 }))).toEqual(['away', 'away', 'away'])
  })
  it('works wherever the camera is, once they have looked at a few known places', () => {
    const someone = person({ camera: { x: -900, y: 200 } }) // The laptop's own camera, with the page on a screen beside it.
    for (const [place, sure] of [[HEADING, READING], [BUTTON, CLICKING], [HEADING, READING]]) someone.looks(place, sure)
    expect(someone.label(...thrice(HEADING, { x: 1100, y: 600 }))).toEqual(Array(6).fill('contact'))
    expect(someone.label(...thrice({ x: -900, y: 300 }))).toEqual(['away', 'away', 'away'])
  })
  it('is not misled when they once looked elsewhere while they clicked', () => {
    const someone = person()
    someone.looks(HEADING, READING)
    someone.looks(BUTTON, CLICKING, { x: 600, y: 1500 }) // Down at the mouse.
    someone.looks(BUTTON)
    expect(someone.label(...thrice(HEADING, { x: 1100, y: 820 }))).toEqual(Array(6).fill('contact'))
    expect(someone.label(...thrice({ x: 700, y: 1400 }))).toEqual(['down', 'down', 'down'])
  })
  it('is right about most of a screen before anything is known', () => {
    expect(person().label(...thrice(HEADING, { x: 1000, y: 500 }))).toEqual(Array(6).fill('contact'))
  })
  it('lets one odd look pass, and leaves closed eyes out', () => {
    const someone = person()
    someone.looks(HEADING, READING)
    expect(someone.label(HEADING, HEADING, { x: 700, y: 1500 }, HEADING, null, HEADING)).toEqual(['contact', 'contact', 'contact', 'contact', null, 'contact'])
  })
  it('learns only from moments with enough steady looks', () => {
    const { map, at } = person()
    expect(map.learn(HEADING, READING, 0, 1000)).toBe(false)
    map.see(at(HEADING), 100)
    expect(map.learn(HEADING, READING, 0, 1000)).toBe(false)
    ;[0, 900, 1800].forEach((x, i) => map.see(at({ x, y: 300 }), 2000 + i))
    expect(map.learn(HEADING, READING, 1900, 2100)).toBe(false) // Their eyes were wandering.
    ;[0, 1, 2].forEach((i) => map.see(at(HEADING), 3000 + i))
    expect(map.learn(HEADING, READING, 2900, 3100)).toBe(true)
  })
})

describe('places in the page', () => {
  it('are turned into places on the screen', () => {
    const page = { screenX: 100, screenY: 50, outerWidth: 1000, innerWidth: 1000, outerHeight: 800, innerHeight: 700, screen: {} }
    expect(onScreen({ x: 10, y: 20 }, page)).toEqual({ x: 110, y: 170 })
    expect(onScreen({ x: 10, y: 20 }, { ...page, innerWidth: 500, innerHeight: 350 })).toEqual({ x: 120, y: 190 }) // Zoomed to 200%.
    expect(onScreen({ x: 10, y: 20 }, { ...page, screenX: 1636, screen: { availLeft: 1536, availTop: 0 } })).toEqual({ x: 110, y: 170 }) // On a second screen.
  })

  describe('that they are given to read', () => {
    beforeEach(() => vi.useFakeTimers())
    afterEach(() => vi.useRealTimers())
    const heading = (box) => ({ getBoundingClientRect: () => ({ left: 80, top: 160, width: 700, height: 120, bottom: 280, ...box }) })
    const page = { screenX: 0, screenY: 0, outerWidth: 1536, innerWidth: 1536, outerHeight: 824, innerHeight: 730, screen: {}, getComputedStyle: () => ({ lineHeight: '40px' }) }

    async function reading(element, { stop } = {}) {
      const { map, at } = person()
      const cancel = map.reading(element, page)
      for (let i = 0; i < 12; i++) {
        await vi.advanceTimersByTimeAsync(300)
        map.see(at(HEADING), performance.now())
        if (stop === i) cancel()
      }
      return map.known.length
    }
    it('teach it where the screen is', async () => {
      expect(await reading(heading())).toBe(1)
    })
    it('are left out when they scrolled away or were replaced', async () => {
      expect(await reading(heading({ top: -300, bottom: -180 }))).toBe(0)
      expect(await reading(heading(), { stop: 3 })).toBe(0)
    })
  })
})
