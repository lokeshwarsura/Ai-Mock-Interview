/*
 * How often the site knows that people look at their own screen, and that they don't. Each sitting in the photos of eyes.py plays an
 * interview: the site learns from a question they start to read and from a button they click, then judges all other looks. The
 * weights come from the other people (folds.json), so nobody is judged by weights that were fitted on them.
 *
 * node tools/face/measure/eyes.mjs <folder>
 */
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { registerHooks } from 'node:module'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { pathToFileURL } from 'node:url'

registerHooks({ resolve: (name, context, next) => next(/^file:.*\/[^./]+$/.test(name) ? `${name}.js` : /^\.{1,2}\/[^.]+$/.test(name) ? `${name}.js` : name, context) }) // The site leaves out ".js".
const LIB = new URL('../../../frontend/src/lib/', import.meta.url)
const PIXEL = 0.0235 // As in gaze.js.
const REPEATS = 20
const WHOLE = { view: [0, 1, 0, 1], question: [0.03, 0.5, 0.12, 0.45], button: [0.03, 0.4, 0.55, 0.88] } // Left, right, top and bottom of the screen.
const PART = { view: [0.225, 0.775, 0, 0.6], question: [0.25, 0.55, 0.08, 0.35], button: [0.25, 0.5, 0.36, 0.6] } // As if the screen were smaller, so some looks miss it.

const [folder] = process.argv.slice(2)
const [seen, truth, folds] = ['eyes', 'truth', 'folds'].map((name) => JSON.parse(readFileSync(join(folder, `${name}.json`))))
const source = readFileSync(new URL('gaze.js', LIB), 'utf8').replace(/'\.\/(\w+)'/g, (_, name) => `'${new URL(name, LIB)}'`)
const temporary = mkdtempSync(join(tmpdir(), 'eyes-'))

/** The site's own code with other weights. */
function withWeights({ side, up }, i) {
  const numbers = [side.level, up.level, ...side.weights, ...up.weights]
  const text = source.replace(/LEVEL = \{ side: [\d.]+, up: [\d.]+ \}/, `LEVEL = { side: ${numbers[0]}, up: ${numbers[1]} }`)
    .replace(/const side = [\d.]+ \* head\.side \+ [\d.]+ \* turn/, `const side = ${numbers[2]} * head.side + ${numbers[3]} * turn`)
    .replace(/const up = [\d.]+ \* head\.up \+ [\d.]+ \* raised \+ [\d.]+ \* (mean\(.*?lift\)\)) \+ [\d.]+ \* (mean\(.*?open\)\))/, `const up = ${numbers[4]} * head.up + ${numbers[5]} * raised + ${numbers[6]} * $1 + ${numbers[7]} * $2`)
  if (numbers.some((n) => !text.includes(`${n}`))) throw new Error('gaze.js has changed, so its weights were not found')
  const file = join(temporary, `gaze${i}.js`)
  writeFileSync(join(temporary, 'package.json'), '{"type":"module"}')
  writeFileSync(file, text)
  return import(pathToFileURL(file))
}

let seed = 7
const random = () => (seed = (seed * 1664525 + 1013904223) % 2 ** 32) / 2 ** 32
const spread = () => Math.sqrt(-2 * Math.log(random() + 1e-12)) * Math.cos(2 * Math.PI * random())
const inside = ({ x, y }, [left, right, top, bottom]) => x >= left && x <= right && y >= top && y <= bottom
const share = (list) => `${Math.round((100 * list.filter(Boolean).length) / list.length)}%`

/** `learnt` lists what each person does before their looks are judged. */
function play({ GazeMap, READING, CLICKING, pointOf }, sittings, { view, question, button }, learnt, result) {
  for (const looks of sittings) {
    const [{ width, height, person }] = looks
    const read = looks.map((t) => ({ ...t, eyes: pointOf(seen[t.photo].matrix, seen[t.photo].movements, seen[t.photo].points, seen[t.photo].aspect) })).filter((t) => t.eyes)
    const pixels = (t, by = [0, 0]) => ({ x: ((t.x - view[0]) * width + by[0] * spread()) / PIXEL, y: ((t.y - view[2]) * height + by[1] * spread()) / PIXEL })
    const screen = { width: ((view[1] - view[0]) * width) / PIXEL, height: ((view[3] - view[2]) * height) / PIXEL }
    const map = new GazeMap()
    const used = new Set()
    for (const [i, what] of learnt.entries()) {
      const options = read.filter((t) => inside(t, what === 'question' ? question : button) && !used.has(t))
      if (!options.length) continue
      const t = options[Math.floor(random() * options.length)]
      const at = (i + 1) * 1e6
      used.add(t)
      map.see(t.eyes, at)
      map.see(t.eyes, at + 1)
      // They read somewhere along the first line, and click somewhere on the button.
      map.learn(pixels(t, what === 'question' ? [3, 1] : [1.5, 1.5]), what === 'question' ? READING : CLICKING, at, at + 1)
    }
    for (const t of read.filter((other) => !used.has(other))) {
      const [label] = map.label([t.eyes], screen)
      const beside = Math.max(view[0] - t.x, 0, t.x - view[1]) * width
      const below = Math.max(view[2] - t.y, 0, t.y - view[3]) * height
      if (beside || below) result.missed.push([(Math.atan(Math.hypot(beside, below) / t.distance) * 180) / Math.PI, label !== 'contact'])
      else (result.people[person] ??= []).push(label === 'contact')
    }
  }
}

const models = await Promise.all(folds.map(withWeights))
for (const learnt of [[], ['question'], ['question', 'button'], ['question', 'button', 'question', 'button']]) {
  const [whole, part] = [{ people: {}, missed: [] }, { people: {}, missed: [] }]
  folds.forEach((fold, i) => {
    const sittings = Object.values(Object.groupBy(truth.filter((t) => fold.people.includes(t.person) && seen[t.photo]), (t) => t.sitting))
    for (let n = 0; n < REPEATS; n++) {
      play(models[i], sittings, WHOLE, learnt, whole)
      play(models[i], sittings, PART, learnt, part)
    }
  })
  const each = Object.values(whole.people).map((list) => parseInt(share(list))).sort((a, b) => a - b)
  const off = [[5, 8], [8, 12], [12, 60]].map(([from, to]) => `${from}-${to}° off ${share(part.missed.filter(([d]) => d > from && d <= to).map(([, noticed]) => noticed))}`)
  console.log(`after ${learnt.join(' + ') || 'nothing'}: on the screen ${share(Object.values(whole.people).flat())} (lowest person ${each[0]}%) | looks past it that were noticed: ${off.join(', ')}`)
}
rmSync(temporary, { recursive: true })
