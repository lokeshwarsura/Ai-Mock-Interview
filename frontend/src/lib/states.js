/** The four states that both the voice and the face model are read as, in the order the server expects. */
export const STATES = [
  { key: 'calm', label: 'Calm' },
  { key: 'upbeat', label: 'Upbeat' },
  { key: 'tense', label: 'Tense' },
  { key: 'low', label: 'Low' },
]
export const labelOf = (key) => (key === 'unsure' ? 'Unclear' : STATES.find((s) => s.key === key)?.label)

/** Mean of some readings, or null when there are none. */
export function average(readings) {
  if (!readings.length) return null
  return readings[0].map((_, i) => readings.reduce((sum, r) => sum + r[i], 0) / readings.length)
}

const LOOKING = ['contact', 'down', 'away']

/** What happened most often in a list, or undefined when it is empty. */
export const mostly = (list, options = LOOKING) =>
  list.length ? options.reduce((best, o) => (list.filter((v) => v === o).length > list.filter((v) => v === best).length ? o : best)) : undefined

/** One entry for every `step` seconds: { t, voice, assured, melody, face, emotions, eyes }, leaving out what wasn't measured. */
export function buildTimeline(voice, looks, step = 3) {
  const last = Math.max(-1, ...voice.map((r) => r.t), ...looks.map((r) => r.t))
  const timeline = []
  for (let t = 0; t <= last && timeline.length < 200; t += step) {
    const inside = (r) => r.t >= t && r.t < t + step
    const heard = voice.filter(inside)
    const spoken = heard.filter((r) => r.reading)
    const melody = average(heard.filter((r) => r.melody !== undefined).map((r) => [r.melody]))
    const seen = looks.filter(inside)
    const face = average(seen.filter((l) => l.reading).map((l) => l.reading))
    const emotions = average(seen.filter((l) => l.emotions).map((l) => l.emotions))
    const eyes = mostly(seen.map((l) => l.looking).filter(Boolean))
    const moment = {
      ...(spoken.length && { voice: average(spoken.map((r) => r.reading)), assured: average(spoken.map((r) => [r.assured]))[0] }),
      ...(melody && { melody: melody[0] }),
      ...(face && { face }),
      ...(emotions && { emotions }),
      ...(eyes && { eyes }),
    }
    if (Object.keys(moment).length) timeline.push({ t, ...moment })
  }
  return timeline
}

/** The index of the largest share. */
export const clearest = (shares) => shares.indexOf(Math.max(...shares))
