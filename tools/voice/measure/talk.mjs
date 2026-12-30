/*
 * How the app hears people who simply talk: they should mostly sound calm and sure. It runs the site's own code on a folder of
 * 16 kHz recordings of one person each, with more talk than silence. The first six seconds stand in for the voice check.
 *
 * node tools/voice/measure/talk.mjs <folder of .wav files> [<file for what the site would send to the server>]
 */
import { readdirSync, readFileSync, writeFileSync } from 'node:fs'
import { registerHooks } from 'node:module'
import { join } from 'node:path'

registerHooks({ resolve: (name, context, next) => next(/^\.{1,2}\/[^.]+$/.test(name) ? `${name}.js` : name, context) }) // The site leaves out ".js".
const SITE = '../../../frontend/'
const ort = await import(`${SITE}node_modules/onnxruntime-web/dist/ort.wasm.bundle.min.mjs`)
const { countUms, logMel, RATE, SECONDS, summarise } = await import(`${SITE}src/lib/tone.js`)
const { melody } = await import(`${SITE}src/lib/pitch.js`)
const { VoiceTone } = await import(`${SITE}src/lib/voiceTone.js`)
const { analyseLevels } = await import(`${SITE}src/lib/pauses.js`)
const { clearest, STATES } = await import(`${SITE}src/lib/states.js`)
const CLEAR = 0.45 // As in backend/app/feedback.py.

const models = new URL(`${SITE}public/models/`, import.meta.url)
const layers = JSON.parse(readFileSync(new URL('voice.json', models)))
ort.env.wasm.numThreads = 1 // More need a browser.
const session = await ort.InferenceSession.create(readFileSync(new URL('voice.onnx', models)))
const model = {
  async run(signal) {
    const { numbers } = await session.run({ input_features: new ort.Tensor('float32', logMel(signal), [1, 80, 300]) })
    return { numbers: summarise(numbers.data, signal), ums: countUms(numbers.data, signal, layers.um), melody: melody(signal) }
  },
}

function readWav(path) {
  const bytes = readFileSync(path)
  if (bytes.readUInt16LE(22) !== 1 || bytes.readUInt32LE(24) !== RATE) throw new Error(`${path} is not one channel at 16 kHz`)
  return Float32Array.from({ length: (bytes.length - 44) / 2 }, (_, i) => bytes.readInt16LE(44 + 2 * i) / 32768)
}

/** The microphone's level 20 times a second. The site takes it from the last 2048 samples, of 48,000 a second in most browsers. */
const LISTENED = Math.round((2048 / 48000) * RATE)
function levelsOf(signal) {
  const loudness = (part) => Math.sqrt(part.reduce((sum, v) => sum + v * v, 0) / part.length)
  return Array.from({ length: Math.floor(signal.length / 800) }, (_, i) => ({ t: (i + 1) / 20, level: loudness(signal.subarray(800 * (i + 1) - LISTENED, 800 * (i + 1))) }))
}

async function listen(signal) {
  const tone = new VoiceTone(layers, model)
  const step = SECONDS * RATE
  const parts = Array.from({ length: Math.floor(signal.length / step) }, (_, i) => signal.slice(i * step, (i + 1) * step))
  for (const part of parts.slice(0, 2)) await tone.learn(part, RATE)
  const timeline = []
  let ums = 0
  for (const [i, part] of parts.entries()) {
    const heard = await tone.read(part, RATE)
    ums += heard?.ums ?? 0
    const own = i >= 2 && heard?.reading // The first two would be compared with themselves.
    timeline.push({ t: i * SECONDS, ...(own && { voice: heard.reading, assured: heard.assured }), ...(heard?.melody && { melody: heard.melody }) })
  }
  return { ...(analyseLevels(levelsOf(signal)) ?? { seconds: 0, pauses: 0, longest: 0, sounded: 0 }), ums, timeline }
}

const [folder, out] = process.argv.slice(2)
const people = {}
for (const name of readdirSync(folder).filter((file) => file.endsWith('.wav'))) people[name.slice(0, -4)] = await listen(readWav(join(folder, name)))
if (out) writeFileSync(out, JSON.stringify(people))

const everyone = Object.values(people)
const later = everyone.flatMap((person) => person.timeline.slice(2))
const read = later.filter((moment) => moment.voice)
const states = read.map(({ voice }) => (Math.max(...voice) < CLEAR ? 'unclear' : STATES[clearest(voice)].key))
const pitch = everyone.flatMap((person) => person.timeline.map((moment) => moment.melody)).filter(Boolean).sort((a, b) => a - b)
const percent = (list, test) => `${((100 * list.filter(test).length) / list.length).toFixed(1)}%`
const total = (key) => everyone.reduce((sum, person) => sum + person[key], 0)
const perMinute = (key) => total(key) / (total('seconds') / 60)
console.log(`${everyone.length} people, ${later.length} stretches of ${SECONDS} seconds, ${percent(later, (moment) => moment.voice)} with enough speech to judge`)
console.log(`${[...STATES.map((s) => s.key), 'unclear'].map((state) => `${state} ${percent(states, (s) => s === state)}`).join(', ')} | unsure ${percent(read, (moment) => moment.assured < 0.5)}`)
console.log(`pitch moves ${[0.05, 0.5, 0.95].map((p) => pitch[Math.floor(p * pitch.length)]?.toFixed(1)).join(' / ')} semitones (number 5, 50 and 95 of 100 stretches)`)
console.log(`${perMinute('pauses').toFixed(1)} long pauses, ${perMinute('ums').toFixed(1)} "um"s and about ${Math.round(perMinute('sounded'))} words a minute, all by the sound`)
process.exit(0)
