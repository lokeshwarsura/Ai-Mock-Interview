import { describe, expect, it } from 'vitest'
import { melody } from './pitch'
import { RATE } from './tone'

/** A voice-like sound, with overtones, whose pitch follows `pitch(t)` in Hz. */
function voice(pitch, { seconds = 3, loud = () => 0.3, noise = 0 } = {}) {
  let phase = 0
  let seed = 1
  return Float32Array.from({ length: seconds * RATE }, (_, i) => {
    const t = i / RATE
    phase += (2 * Math.PI * pitch(t)) / RATE
    seed = (seed * 16807) % 2147483647
    const tones = [1, 0.8, 0.6, 0.4, 0.2].reduce((sum, size, n) => sum + size * Math.sin((n + 1) * phase), 0)
    return loud(t) * (tones / 3) + noise * (seed / 2147483647 - 0.5)
  })
}
const semitones = (base, size, times) => (t) => base * 2 ** ((size * Math.sin(2 * Math.PI * times * t)) / 12)

describe('melody', () => {
  it('is near nothing for a voice that stays on one note', () => {
    for (const base of [95, 130, 210, 300]) expect(melody(voice(() => base))).toBeLessThan(0.3)
  })
  it('grows with how far the voice moves, whoever is speaking', () => {
    const [flat, normal, lively] = [1, 3, 6].map((size) => melody(voice(semitones(120, size, 0.7))))
    expect(flat).toBeLessThan(normal)
    expect(normal).toBeLessThan(lively)
    expect(melody(voice(semitones(220, 3, 0.7)))).toBeCloseTo(normal, 0)
  })
  it('is not fooled by some background noise or by pauses', () => {
    const clean = melody(voice(semitones(140, 3, 0.7)))
    expect(Math.abs(melody(voice(semitones(140, 3, 0.7), { noise: 0.08 })) - clean)).toBeLessThan(0.6)
    expect(Math.abs(melody(voice(semitones(140, 3, 0.7), { loud: (t) => (t % 1 < 0.6 ? 0.3 : 0) })) - clean)).toBeLessThan(0.9)
  })
  it('says nothing about silence, noise or half a second of voice', () => {
    expect(melody(new Float32Array(3 * RATE))).toBeNull()
    expect(melody(voice(() => 100, { loud: () => 0, noise: 0.5 }))).toBeNull()
    expect(melody(voice(() => 120, { loud: (t) => (t < 0.4 ? 0.3 : 0) }))).toBeNull()
  })
})
