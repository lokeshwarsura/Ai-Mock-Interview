import { describe, expect, it } from 'vitest'
import { bodyOf, handsOf, headOf, isFacing, summariseBody } from './body'

const matrix = (side, up) => {
  const [a, b] = [side, up].map((d) => (d * Math.PI) / 180)
  return [1, 0, 0, 0, 0, 1, 0, 0, Math.sin(a) * Math.cos(b), Math.sin(b), Math.cos(a) * Math.cos(b), 0, 0, 0, -40, 1]
}

it('reads the direction of the head', () => {
  const head = headOf(matrix(20, -10))
  expect([head.side, head.up].map(Math.round)).toEqual([20, -10])
  expect(isFacing(head)).toBe(true)
  expect(isFacing(headOf(matrix(-45, 0)))).toBe(false)
})

const FACE = { left: 0.4, top: 0.15, width: 0.2, height: 0.35 }
const hand = (x, y) => Array.from({ length: 21 }, (_, i) => ({ x: x + 0.02 * Math.sin(i), y: y + 0.03 * Math.cos(i) }))

describe('hands', () => {
  const touching = (x, y, face = FACE) => handsOf([hand(x, y)], face)[0].touching
  it('tells a hand at the face from one beside it', () => {
    expect(touching(0.5, 0.45)).toBe(true) // on the chin
    expect(touching(0.62, 0.3)).toBe(true) // at the ear
    expect(touching(0.72, 0.3)).toBe(false) // held up next to the head
    expect(touching(0.5, 0.75)).toBe(false) // in front of the chest
    expect(touching(0.5, 0.45, null)).toBe(false)
  })
  it('knows how far a hand is from the edge of the picture', () => {
    expect(handsOf([hand(0.5, 0.9), hand(0.05, 0.5)], FACE).map((h) => h.edge)).toEqual([expect.closeTo(0.1, 1), expect.closeTo(0.067, 1)])
  })
})

describe('body language over an answer', () => {
  const body = ({ lift = 0, shift = 0, seen = 1, closer = 1 } = {}) => {
    const points = Array.from({ length: 33 }, () => ({ x: 0.5, y: 0.5, visibility: 0 }))
    points[11] = { x: 0.5 + 0.15 * closer + shift, y: 0.6 - lift, visibility: seen }
    points[12] = { x: 0.5 - 0.15 * closer + shift, y: 0.6, visibility: seen }
    return bodyOf(points)
  }
  // The body and the hands take turns: one look has the shoulders, the next one the hands.
  const answer = (bodies, places) => summariseBody(bodies.flatMap((b, i) => [{ body: b, hands: null }, { body: null, hands: handsOf(places[i].map(([x, y]) => hand(x, y)), FACE) }]))
  const still = Array(10).fill(body())
  const lap = Array(10).fill([])

  it("needs the shoulders, and doesn't guess without them", () => {
    expect(body({ seen: 0 })).toBeNull()
    expect(summariseBody([])).toBeNull()
  })
  it('says so when no hand was ever in view', () => {
    expect(answer(still, lap)).toEqual({ looks: 10, gestures: null, touching_face: 0, swaying: 0, slumped: 0 })
  })
  it('counts moving hands, and hands that come up and go down again', () => {
    const resting = Array(10).fill([[0.5, 0.8]])
    expect(answer(still, resting).gestures).toBe(0)
    expect(answer(still, resting.map((h, i) => (i % 2 ? h : [[0.6, 0.7]]))).gestures).toBe(1)
    expect(answer(still, lap.map((h, i) => (i === 4 || i === 5 ? [[0.5, 0.75]] : h))).gestures).toBeCloseTo(2 / 9)
  })
  it("doesn't count a hand at the edge that is seen in one look and not in the next", () => {
    expect(answer(still, lap.map((h, i) => (i % 2 ? h : [[0.5, 0.96]]))).gestures).toBe(0)
  })
  it('follows two hands, whichever is found first', () => {
    const both = [[0.3, 0.7], [0.7, 0.7]]
    expect(answer(still, lap.map((_, i) => (i % 2 ? both : [...both].reverse()))).gestures).toBe(0)
  })
  it("doesn't take leaning in for moving about", () => {
    const nearer = Array.from({ length: 12 }, (_, i) => body({ closer: i % 4 === 3 ? 1.25 : 1 }))
    expect(answer(nearer, Array(12).fill([[0.5, 0.8]]))).toMatchObject({ gestures: 0, swaying: 0 })
  })
  it('sees a hand at the face, swaying and a leaning body', () => {
    expect(answer(still, lap.map((h, i) => (i < 3 ? [[0.5, 0.45]] : h))).touching_face).toBeCloseTo(0.3)
    expect(answer([...Array(6).fill(body()), ...Array(4).fill(body({ shift: 0.15 }))], lap).swaying).toBeCloseTo(0.4)
    expect(answer(Array(10).fill(body({ lift: 0.15 })), lap).slumped).toBe(1)
  })
})
