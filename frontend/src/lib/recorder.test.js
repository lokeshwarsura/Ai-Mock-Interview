import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { UsualFace } from './faceMood'
import { GazeMap, READING } from './gaze'
import { AnswerRecorder } from './recorder'

describe('the eyes during an answer', () => {
  beforeEach(() => vi.stubGlobal('window', { screen: { width: 1536, height: 864 } }))
  afterEach(() => vi.unstubAllGlobals())

  const SCREEN = { x: -8, y: 6 } // Centimetres from the camera.
  const DESK = { x: 0, y: 45 }
  async function answer(points, camera = { gaze: new GazeMap() }) {
    const recorder = new AnswerRecorder({ camera })
    recorder.looks = points.map((point, i) => ({ t: i * 0.3, inFrame: true, facing: true, point }))
    return recorder.finish()
  }

  it('count at every look, not once every three seconds', async () => {
    const { eyes, timeline } = await answer([...Array(14).fill(SCREEN), ...Array(6).fill(DESK)])
    expect(eyes).toEqual({ contact: 14, down: 6, away: 0 })
    expect(timeline.map((m) => m.eyes)).toEqual(['contact', 'down'])
  })
  it('are judged with what is learned by the end of the answer', async () => {
    const gaze = new GazeMap()
    const off = { x: 45, y: 2 } // A camera far to the left of the screen.
    const looks = Array(12).fill({ x: SCREEN.x + off.x, y: SCREEN.y + off.y })
    expect((await answer(looks, { gaze })).eyes.away).toBe(12)
    for (let i = 1; i <= 3; i++) {
      ;[0, 1, 2].forEach((n) => gaze.see({ x: 600 * 0.0235 - 18 + off.x, y: 200 * 0.0235 + off.y }, i * 20_000 + n))
      gaze.learn({ x: 600, y: 200 }, READING, i * 20_000, i * 20_000 + 2)
    }
    expect((await answer(looks, { gaze })).eyes).toEqual({ contact: 12, down: 0, away: 0 })
  })
  it('are judged together with the face, which is compared with how it looked until then', async () => {
    const [average, stern] = [[4, 0, 0, 0, 0, 0, 0], [3, 0, 0, 0, 4, 0, 0]]
    const recorder = new AnswerRecorder({ camera: { gaze: new GazeMap(), face: new UsualFace(average) } })
    recorder.looks = Array.from({ length: 6 }, (_, i) => ({ t: i * 0.6, inFrame: true, facing: true, point: SCREEN, scores: stern }))
    recorder.looks.forEach((l) => recorder.camera.face.see(l.scores))
    expect(await recorder.finish()).toMatchObject({ expressions: [6, 0, 0, 0, 0, 0, 0], eyes: { contact: 6, down: 0, away: 0 } })
  })
  it('come with the "um"s heard in the voice, or nothing when the voice could not be read', async () => {
    const recorder = new AnswerRecorder({ tone: {} })
    recorder.voice = [{ t: 0, ums: 2 }, { t: 3, ums: 0, melody: 1.5 }, { t: 6, ums: 1 }]
    expect(await recorder.finish()).toMatchObject({ ums: 3, method: 2, timeline: [{ t: 3, melody: 1.5 }] })
    expect((await new AnswerRecorder({}).finish()).ums).toBeNull()
  })
  it('are left out when they were never seen, or there is no camera', async () => {
    expect((await answer(Array(8).fill(null))).eyes).toBeNull()
    expect((await answer([], undefined)).eyes).toBeNull()
  })
})
