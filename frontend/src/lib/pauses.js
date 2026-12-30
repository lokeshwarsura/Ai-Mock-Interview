// A word fades before it ends, so a gap in the sound is longer than the pause between two words. This one stands for 1.5 seconds.
const LONG_GAP = 1.75
// The limits and WORDS_A_BEAT fit the timed transcripts of people talking in meetings (tools/voice/measure).
const SILENT_MIC = 0.0015
const DIP = 4.5 // dB between two beats
const WORDS_A_BEAT = 1.08

const percentile = (sorted, p) => sorted[Math.min(sorted.length - 1, Math.floor(p * sorted.length))]

/** Speech gets louder and quieter with every syllable or so. Counts how often, among sounds of at least `least`. */
function countBeats(levels, least) {
  const loud = levels.map((v) => 20 * Math.log10(v + 1e-6))
  let beats = 0
  let top = -Infinity
  let low = Infinity
  for (let i = 1; i < loud.length - 1; i++) {
    low = Math.min(low, loud[i])
    if (levels[i] < least || loud[i] <= loud[i - 1] || loud[i] < loud[i + 1]) continue
    if (!beats || (loud[i] - low >= DIP && top - low >= DIP)) beats += 1
    else if (loud[i] <= top) continue
    top = low = loud[i]
  }
  return beats
}

/**
 * Finds speech and pauses from microphone levels ({ t: seconds, level: 0-1 }), 20 a second.
 * The threshold adapts to the recording's own background noise.
 * Silence before the first and after the last word is not a pause.
 * `sounded` is about how many words were spoken, going by the sound alone. It shows when the browser missed many of them.
 * Returns null when no speech was detected.
 */
export function analyseLevels(samples) {
  if (samples.length < 10) return null
  const levels = samples.map((s) => s.level)
  const sorted = [...levels].sort((a, b) => a - b)
  const floor = percentile(sorted, 0.1)
  const peak = percentile(sorted, 0.95)
  if (peak < SILENT_MIC) return null
  const above = (share) => floor + share * (peak - floor)
  const loud = samples.filter((s) => s.level >= above(0.08))
  let pauses = 0
  let longest = 0
  for (let i = 1; i < loud.length; i++) {
    const gap = loud[i].t - loud[i - 1].t
    if (gap >= LONG_GAP) {
      pauses += 1
      longest = Math.max(longest, gap)
    }
  }
  return { seconds: loud.at(-1).t - loud[0].t, pauses, longest, sounded: Math.round(WORDS_A_BEAT * countBeats(levels, above(0.15))) }
}
