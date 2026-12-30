/** Prepares sound for the speech model: the picture of the sound it expects, and the summary of what it found. */
export const RATE = 16000
export const SECONDS = 3
const HOP = 160
const WINDOW = 400
const MELS = 80
const BINS = WINDOW / 2 + 1
const FRAMES = (SECONDS * RATE) / HOP
const STEP = 320 // The model gives one row of numbers for every 20 ms.

/** Averages groups of samples down to 16 kHz, which also filters out most of what 16 kHz can't hold. */
export function toRate(signal, rate) {
  if (rate === RATE) return signal
  const ratio = rate / RATE
  const out = new Float32Array(Math.floor(signal.length / ratio))
  for (let i = 0; i < out.length; i++) {
    const from = i * ratio
    const to = Math.max(from + ratio, from + 1)
    let sum = 0
    let count = 0
    for (let j = Math.floor(from); j < to && j < signal.length; j++) {
      sum += signal[j]
      count++
    }
    out[i] = count ? sum / count : 0
  }
  return out
}

function loudness(signal, size, hop) {
  const out = []
  for (let start = 0; start + size <= signal.length; start += hop) {
    let sum = 0
    for (let i = start; i < start + size; i++) sum += signal[i] * signal[i]
    out.push(sum / size)
  }
  return out
}

/** The value a share of the list lies below, between neighbours where needed. */
function quantile(values, share) {
  const sorted = [...values].sort((a, b) => a - b)
  const at = share * (sorted.length - 1)
  const low = Math.floor(at)
  return sorted[low] + (at - low) * ((sorted[low + 1] ?? sorted[low]) - sorted[low])
}

/** False for silence, a steady hum, or a few seconds with only a word or so in them. */
export function hasSpeech(signal) {
  const levels = loudness(signal, 512, HOP).map((v) => Math.log(v + 1e-9))
  if (levels.length < 40) return false
  const floor = quantile(levels, 0.05)
  const peak = quantile(levels, 0.95)
  if (peak < -13 || peak - floor < 1.5) return false
  return levels.filter((v) => v > floor + 0.35 * (peak - floor)).length >= 30
}

const hann = Float64Array.from({ length: WINDOW }, (_, i) => 0.5 - 0.5 * Math.cos((2 * Math.PI * i) / WINDOW))
const cosines = Float64Array.from({ length: WINDOW }, (_, i) => Math.cos((2 * Math.PI * i) / WINDOW))
const sines = Float64Array.from({ length: WINDOW }, (_, i) => Math.sin((2 * Math.PI * i) / WINDOW))

const toHz = (mel) => (mel < 15 ? (mel * 200) / 3 : 1000 * Math.exp(((mel - 15) * Math.log(6.4)) / 27))
const TOP_MEL = 15 + (Math.log(8) * 27) / Math.log(6.4) // 8 kHz
const edges = Array.from({ length: MELS + 2 }, (_, i) => toHz((i * TOP_MEL) / (MELS + 1)))
const filters = Array.from({ length: MELS }, (_, m) => {
  const [low, middle, high] = edges.slice(m, m + 3)
  return Array.from({ length: BINS }, (_, k) => {
    const hz = (k * RATE) / WINDOW
    return [k, (Math.max(0, Math.min((hz - low) / (middle - low), (high - hz) / (high - middle))) * 2) / (high - low)]
  }).filter(([, weight]) => weight > 0)
})

/** Whisper's picture of three seconds of 16 kHz sound: 80 pitch bands by 300 moments. */
export function logMel(sound) {
  const signal = new Float32Array(SECONDS * RATE)
  signal.set(sound.subarray(0, signal.length))
  const half = WINDOW / 2
  const at = (i) => signal[i < 0 ? -i : i >= signal.length ? 2 * signal.length - 2 - i : i]
  const out = new Float32Array(MELS * FRAMES)
  const frame = new Float64Array(WINDOW)
  const spectrum = new Float64Array(BINS)
  let top = -Infinity
  for (let t = 0; t < FRAMES; t++) {
    for (let i = 0; i < WINDOW; i++) frame[i] = at(t * HOP - half + i) * hann[i]
    for (let k = 0; k < BINS; k++) {
      let re = 0
      let im = 0
      for (let i = 0, turn = 0; i < WINDOW; i++) {
        re += frame[i] * cosines[turn]
        im -= frame[i] * sines[turn]
        turn += k
        if (turn >= WINDOW) turn -= WINDOW
      }
      spectrum[k] = re * re + im * im
    }
    filters.forEach((filter, m) => {
      let sum = 0
      for (const [k, weight] of filter) sum += weight * spectrum[k]
      const level = Math.log10(Math.max(sum, 1e-10))
      out[m * FRAMES + t] = level
      if (level > top) top = level
    })
  }
  return out.map((v) => (Math.max(v, top - 8) + 4) / 4)
}

const ROWS = FRAMES / 2
const levelsOf = (signal) => loudness(signal, STEP, STEP).map((v) => Math.sqrt(v + 1e-12))

/** How loud a voice gets, and the share of the time it is heard. `usual` is how loud that person normally gets. */
export function loudnessOf(signal, usual) {
  const levels = levelsOf(signal)
  const peak = quantile(levels, 0.95)
  return { peak, share: levels.filter((v) => v > 0.2 * (usual ?? peak)).length / levels.length }
}

/** The rows of the model's numbers with speech in them. */
function spokenRows(signal) {
  const levels = levelsOf(signal)
  const quiet = 0.15 * quantile(levels, 0.95)
  return levels.flatMap((v, i) => (v > quiet && i < ROWS ? [i] : []))
}

const SMOOTH = 2 // Rows on either side that are averaged with each one.
const SHORTEST = 8 // 0.16 seconds
const UM = 1.5 // From here a row sounds like an "um". With this limit the count comes out right on average (tools/voice/ums.py).

/**
 * How often "um" or "uh" was said, which browsers leave out of the text. The layer is trained by tools/voice/ums.py. Its first
 * weights are for each row, the others for the average of all rows with speech, which tells how this voice and room sound.
 */
export function countUms(rows, signal, { weights, offset }) {
  const width = rows.length / ROWS
  const spoken = spokenRows(signal)
  const weigh = (i, from) => {
    let sum = 0
    for (let c = 0; c < width; c++) sum += weights[from + c] * rows[i * width + c]
    return sum
  }
  const usual = spoken.reduce((sum, i) => sum + weigh(i, width), 0) / spoken.length
  const scores = new Float32Array(ROWS).fill(-9)
  for (const i of spoken) scores[i] = weigh(i, 0) + usual + offset
  let ums = 0
  let run = 0
  for (let i = 0; i < ROWS; i++) {
    let sum = 0
    for (let j = i - SMOOTH; j <= i + SMOOTH; j++) sum += scores[j] ?? 0
    run = sum / (2 * SMOOTH + 1) > UM ? run + 1 : 0
    if (run === SHORTEST) ums += 1
  }
  return ums
}

/** The average and the spread of the model's numbers over the moments with speech in them. */
export function summarise(rows, signal) {
  const width = rows.length / ROWS
  const spoken = spokenRows(signal)
  const out = new Float32Array(2 * width)
  for (let c = 0; c < width; c++) {
    let mean = 0
    for (const i of spoken) mean += rows[i * width + c] / spoken.length
    let spread = 0
    for (const i of spoken) spread += (rows[i * width + c] - mean) ** 2 / spoken.length
    out[c] = mean
    out[width + c] = Math.sqrt(spread)
  }
  return out
}
