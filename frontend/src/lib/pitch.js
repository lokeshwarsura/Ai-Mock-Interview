/** How much the pitch of a voice moves. A lively voice goes up and down, a flat one stays near one note. */
import { RATE } from './tone'

const SKIP = 2 // 8 kHz is plenty for pitch.
const HZ = RATE / SKIP
const FRAME = 240 // 30 ms
const HOP = 160 // 20 ms
const SHORTEST = Math.floor(HZ / 400) // The pitch of a voice lies between 70 and 400 Hz.
const LONGEST = Math.ceil(HZ / 70)
const CLEAR = 0.6 // How well a moment has to repeat itself to be a voiced sound.
const ENOUGH = 30 // Voiced moments, so 0.6 seconds.
const REACH = 1.7 // How far above and below their middle pitch one person goes within a few seconds.

/** How well the sound at `start` repeats itself after each number of samples, from 0 to 1. */
function repeats(x, start) {
  let first = 0
  for (let i = start; i < start + FRAME; i++) first += x[i] * x[i]
  const found = new Float32Array(LONGEST + 2)
  for (let lag = SHORTEST - 1; lag < found.length; lag++) {
    let both = 0
    let second = 0
    for (let i = start; i < start + FRAME; i++) {
      both += x[i] * x[i + lag]
      second += x[i + lag] * x[i + lag]
    }
    found[lag] = both / Math.sqrt(first * second + 1e-12)
  }
  return found
}

/** The number of samples after which the sound repeats itself, or null when it is not a clear voice. */
function period(found, from, to) {
  let best = 0
  for (let lag = from; lag <= to; lag++) best = Math.max(best, found[lag])
  if (best < CLEAR) return null
  // Twice the period repeats just as well, so the shortest one that is nearly as good is the right one.
  for (let lag = from; lag <= to; lag++) {
    const [before, here, after] = found.subarray(lag - 1, lag + 2)
    if (here < 0.9 * best || here < before || here < after) continue
    const bend = before - 2 * here + after
    return lag + (bend < 0 ? (before - after) / (2 * bend) : 0)
  }
  return null
}

const at = (sorted, share) => sorted[Math.round(share * (sorted.length - 1))]
const found = (values) => values.filter((v) => v !== null).sort((a, b) => a - b)

/** The spread of the pitch over a few seconds of 16 kHz sound, in semitones. Null when too little of it is voice. */
export function melody(sound) {
  const x = Float32Array.from({ length: Math.floor(sound.length / SKIP) }, (_, i) => (sound[SKIP * i] + sound[SKIP * i + 1]) / 2)
  const starts = Array.from({ length: Math.max(0, Math.floor((x.length - FRAME - LONGEST - 1) / HOP)) }, (_, i) => i * HOP)
  const power = starts.map((s) => x.subarray(s, s + FRAME).reduce((sum, v) => sum + v * v, 0) / FRAME)
  const quiet = 0.02 * Math.max(1e-6, ...power)
  const moments = starts.filter((_, i) => power[i] > quiet).map((s) => repeats(x, s))
  const rough = found(moments.map((m) => period(m, SHORTEST, LONGEST)))
  if (rough.length < ENOUGH) return null
  // The second time only around their own middle pitch, because half or twice the pitch is the usual mistake.
  const middle = at(rough, 0.5)
  const pitches = found(moments.map((m) => period(m, Math.max(SHORTEST, Math.round(middle / REACH)), Math.min(LONGEST, Math.round(middle * REACH)))))
  if (pitches.length < ENOUGH) return null
  // From the 10th to the 90th percent, so that a few misread moments don't count. In a bell curve that is 2.56 times the spread.
  return (12 * Math.log2(at(pitches, 0.9) / at(pitches, 0.1))) / 2.56
}
