import { afterEach, describe, expect, it, vi } from 'vitest'
import { summariseCamera } from './camera'
import { FaceCamera } from './camera'
import { recent, enlarge, FaceMood, toGrey, toShares, toStates, UsualFace } from './faceMood'
import { partsTold } from './parts'
import { listNames } from './progress'
import { analyseLevels } from './pauses'
import { readFaces } from './recorder'
import { buildTimeline } from './states'
import { countUms, hasSpeech, logMel, loudnessOf, summarise } from './tone'
import { VoiceTone, weigh } from './voiceTone'

/** Builds 20 level readings a second from [seconds, level] parts. */
const record = (...parts) => {
  let t = 0
  return parts.flatMap(([seconds, level]) =>
    Array.from({ length: seconds * 20 }, () => ({ t: (t += 0.05), level: level * (0.95 + 0.1 * Math.random()) })),
  )
}

describe('pauses', () => {
  it('counts long gaps between words, not silence at either end', () => {
    const result = analyseLevels(record([3, 0.002], [5, 0.1], [2, 0.002], [5, 0.1], [1, 0.002], [2, 0.1], [4, 0.002]))
    expect(result.pauses).toBe(1)
    expect(result.longest).toBeCloseTo(2, 0)
    expect(result.seconds).toBeCloseTo(15, 0)
  })
  it('works in a noisy room', () => {
    expect(analyseLevels(record([4, 0.12], [2, 0.03], [4, 0.12])).pauses).toBe(1)
  })
  it('does not take a quiet word for a pause', () => {
    expect(analyseLevels(record([4, 0.1], [1, 0.0015], [1, 0.012], [1, 0.0015], [4, 0.1])).pauses).toBe(0)
  })
  it('allows for words that fade before they end: a gap in the sound is longer than the pause', () => {
    expect(analyseLevels(record([4, 0.1], [1.6, 0.002], [4, 0.1])).pauses).toBe(0)
    expect(analyseLevels(record([4, 0.1], [1.9, 0.002], [4, 0.1])).pauses).toBe(1)
  })
  it('works with a quiet microphone', () => {
    expect(analyseLevels(record([4, 0.005], [1, 0.0001], [1, 0.0006], [1, 0.0001], [4, 0.005])).pauses).toBe(0)
    expect(analyseLevels(record([4, 0.005], [3, 0.0001], [4, 0.005])).pauses).toBe(1)
  })
  it('estimates from the sound how much was said, for when the browser misses words', () => {
    // 2.5 beats a second for 12 seconds, the way syllables rise and fall.
    const beats = Array.from({ length: 12 * 20 }, (_, i) => ({ t: i / 20, level: 0.02 + 0.08 * (0.5 + 0.5 * Math.cos((2 * Math.PI * 2.5 * i) / 20)) }))
    expect(analyseLevels(beats).sounded).toBeGreaterThan(25)
    expect(analyseLevels(beats).sounded).toBeLessThan(38)
    expect(analyseLevels(record([12, 0.1])).sounded).toBeLessThan(6)
  })
  it('reports nothing for a silent or empty recording', () => {
    expect(analyseLevels(record([10, 0.001]))).toBeNull()
    expect(analyseLevels([])).toBeNull()
  })
})

describe('camera', () => {
  it('reports shares, and nothing when there is too little to go on', () => {
    const looks = [...Array(6).fill({ inFrame: true, facing: true }), ...Array(4).fill({ inFrame: false, facing: false })]
    expect(summariseCamera(looks)).toEqual({ in_frame: 0.6, facing_screen: 0.6 })
    expect(summariseCamera(looks.slice(0, 3))).toEqual({})
  })
})

describe('voice and face readings', () => {
  it('puts both on one timeline and leaves out what was not measured', () => {
    const voice = [{ t: 0.5, reading: [1, 0, 0, 0], assured: 0.4, melody: 1, ums: 0 }, { t: 2, reading: [0, 1, 0, 0], assured: 0.8, melody: 3, ums: 1 }, { t: 7, reading: [0, 0, 1, 0], assured: 1, ums: 0 }, { t: 10, ums: 2 }]
    const looks = [{ t: 1, reading: [0, 0, 0, 1], looking: 'down' }, { t: 2, looking: 'contact' }, { t: 2.5, looking: 'contact' }, { t: 4 }]
    const timeline = buildTimeline(voice, looks)
    expect(timeline[0].assured).toBeCloseTo(0.6)
    expect(timeline).toEqual([
      { t: 0, voice: [0.5, 0.5, 0, 0], assured: timeline[0].assured, melody: 2, face: [0, 0, 0, 1], eyes: 'contact' },
      { t: 6, voice: [0, 0, 1, 0], assured: 1 },
    ])
    expect(buildTimeline([], [])).toEqual([])
  })
  it('keeps all seven expressions for every few seconds', () => {
    const happy = [0, 1, 0, 0, 0, 0, 0]
    const sad = [0, 0, 0, 1, 0, 0, 0]
    const looks = [{ t: 0, reading: [0, 1, 0, 0], emotions: happy }, { t: 1, reading: [0, 0, 0, 1], emotions: sad }, { t: 2, looking: 'down' }]
    expect(buildTimeline([], looks)[0].emotions).toEqual([0, 0.5, 0, 0.5, 0, 0, 0])
    expect(readFaces(looks)).toEqual({ method: 2, timeline: [{ t: 0, face: [0, 0.5, 0, 0.5], emotions: [0, 0.5, 0, 0.5, 0, 0, 0] }], expressions: [0, 1, 0, 1, 0, 0, 0] })
    expect(readFaces([{ t: 0 }])).toEqual({})
  })
  it('turns seven expressions into four states that add up to one', () => {
    const only = (i) => toStates(toShares(Array.from({ length: 7 }, (_, j) => (i === j ? 20 : 0)))).map(Math.round)
    expect([0, 1, 2, 3, 4, 5, 6].map((i) => only(i).indexOf(1))).toEqual([0, 1, 1, 3, 2, 2, 2])
    expect(toStates(toShares([1, 2, 3, 4, 5, 6, 7])).reduce((a, b) => a + b)).toBeCloseTo(1)
  })
  it('enlarges a picture smoothly', () => {
    const large = enlarge(Float32Array.from([0, 100, 0, 100]), 2, 4)
    expect([...large.slice(0, 4)]).toEqual([0, 25, 75, 100])
  })
  it('makes grey levels', () => {
    expect([...toGrey([255, 255, 255, 255, 0, 0, 0, 255])].map(Math.round)).toEqual([255, 0])
  })
  it('counts the corners of the mouth going up as a smile', async () => {
    const layer = { names: ['mouthSmileLeft'], weights: [[0], [6], [0], [0], [0], [0], [0]] }
    const mood = new FaceMood(layer, { run: async () => [4, 0, 0, 0, 0, 0, 0] })
    expect(toShares(await mood.score([], {}))[0]).toBeGreaterThan(0.8)
    expect(toShares(await mood.score([], { mouthSmileLeft: 0.9 }))[1]).toBeGreaterThan(0.7)
  })
  describe('a face compared with how it usually looks', () => {
    const NEUTRAL = [4, 0, 0, 0, 0, 0, 0]
    const STERN = [3, 0, 0, 0, 4, 0, 0]
    const SMILE = [0, 5, 0, 0, 0, 0, 0]
    const looks = (...scores) => scores.map((s) => ({ facing: true, scores: s }))
    const face = (...seen) => {
      const known = new UsualFace(NEUTRAL)
      seen.forEach((s) => known.see(s))
      return known
    }
    it('is neutral when it always looks stern', () => {
      expect(face(STERN, STERN).read(looks(STERN))[0].emotions[4]).toBeGreaterThan(0.5) // Too little seen of it to know.
      const [{ emotions, reading }] = face(STERN, STERN, [9, 9, 9, 9, 9, 9, 9], STERN).read(looks(STERN))
      expect(emotions[0]).toBeGreaterThan(0.8)
      expect(reading[0]).toBe(emotions[0])
    })
    it('still shows a change', () => {
      const angry = [2, 0, 0, 0, 9, 0, 0]
      expect(face(...Array(9).fill(STERN), angry, angry).read(looks(angry))[0].emotions[4]).toBeGreaterThan(0.8)
    })
    it('is not usually smiling, so a cheerful person keeps their smiles', () => {
      expect(face(...Array(20).fill(SMILE), ...Array(4).fill(NEUTRAL)).read(looks(SMILE))[0].emotions[1]).toBeGreaterThan(0.9)
    })
    it('starts afresh after it was turned away, and leaves looks without a reading alone', () => {
      const [first, away, last] = face().read([...looks(SMILE), { facing: false, turn: 2 }, ...looks(NEUTRAL)])
      expect(first.emotions[1]).toBeGreaterThan(0.9)
      expect(away).toEqual({ facing: false, turn: 2 })
      expect(last.emotions[1]).toBeLessThan(0.1)
    })
    it('is passed on to the next camera with what is known about the eyes', () => {
      const [camera, next] = [new FaceCamera(), new FaceCamera()]
      camera.face = face(STERN)
      next.adopt(camera.learned)
      expect(next.face).toBe(camera.face)
      expect(next.gaze).toBe(camera.gaze)
    })
  })
  it('weighs a change in the voice into shares that add up to one', () => {
    const [a, b] = weigh({ weights: [[1, 0], [0, 1]], offsets: [1, 0] }, [1, 1])
    expect(a).toBeCloseTo(Math.E / (Math.E + 1))
    expect(a + b).toBeCloseTo(1)
  })
  const rate = 16000
  const hum = Float32Array.from({ length: 3 * rate }, (_, i) => 0.2 * Math.sin((2 * Math.PI * 1000 * i) / rate) * (Math.sin(i / 1500) > -0.5 ? 1 : 0.05))
  const layers = { mood: { weights: [[0, 9], [0, 0]], offsets: [0, 0] }, confidence: { weights: [[9, 0], [0, 0]], offsets: [0, 0] } }
  it('hears nothing in silence, and learns the ordinary voice before judging', async () => {
    const heard = [[1, 1], [3, 1], [2, 5]].map((numbers) => ({ numbers, ums: 0, melody: 2 }))
    const tone = new VoiceTone(layers, { run: async () => heard.shift() })
    expect(hasSpeech(new Float32Array(3 * rate))).toBe(false)
    expect(await tone.learn(new Float32Array(3 * rate), rate)).toBe(false)
    expect(tone.ordinary).toHaveLength(0)
    expect(await tone.read(hum, rate)).toEqual({ ums: 0, melody: 2 }) // Without a voice check the first moment is the ordinary voice.
    expect(await tone.learn(hum, rate)).toBe(true)
    const { reading, assured } = await tone.read(hum, rate)
    expect(reading[0]).toBeGreaterThan(0.99) // The second number rose by 4 from its ordinary 1.
    expect(assured).toBeCloseTo(0.5) // The first is at its ordinary 2.
  })
  it('does not judge a moment that is mostly silence, or someone else further away', async () => {
    const tone = new VoiceTone(layers, { run: async () => ({ numbers: [1, 1], ums: 1, melody: null }) })
    const word = hum.map((v, i) => (i < 0.8 * rate ? v : 0))
    expect(loudnessOf(hum).share).toBeGreaterThan(0.3)
    expect(loudnessOf(word).share).toBeLessThan(0.3)
    expect(await tone.learn(word, rate)).toBe(false)
    expect(tone.ordinary).toHaveLength(0)
    await tone.learn(hum, rate)
    await tone.learn(hum, rate)
    expect(await tone.read(word, rate)).toEqual({ ums: 1 }) // An "um" in a silence still counts.
    expect(await tone.read(hum.map((v) => 0.2 * v), rate)).toBeNull()
    expect(await tone.read(hum, rate)).toHaveProperty('reading')
  })
  it('learns from the answers how loud someone talks, because a line read aloud is often louder', async () => {
    const tone = new VoiceTone(layers, { run: async () => ({ numbers: [1, 1], ums: 0, melody: null }) })
    const softer = (share) => hum.map((v) => share * v)
    await tone.learn(hum, rate)
    await tone.learn(hum, rate)
    expect(await tone.read(softer(0.25), rate)).toBeNull()
    for (let i = 0; i < 4; i++) expect(await tone.read(softer(0.5), rate)).toHaveProperty('reading')
    expect(await tone.read(softer(0.25), rate)).toHaveProperty('reading')
  })
  describe('with a voice check', () => {
    afterEach(() => vi.useRealTimers())
    it('looks at the last seconds again and again until two of them were full of speech', async () => {
      vi.useFakeTimers()
      const heard = [null, null, new Float32Array(3 * rate), hum, hum, hum]
      const mic = { rate, recent: () => heard.shift() }
      const tone = new VoiceTone(layers, { run: async () => ({ numbers: [1, 1], ums: 0, melody: null }) })
      const ready = vi.fn()
      tone.learnFrom(mic, ready)
      await vi.advanceTimersByTimeAsync(4000)
      expect(tone.ordinary).toHaveLength(1)
      await vi.advanceTimersByTimeAsync(2900) // The next one has to be new words.
      expect(tone.ordinary).toHaveLength(1)
      expect(ready).not.toHaveBeenCalled()
      await vi.advanceTimersByTimeAsync(100)
      expect(ready).toHaveBeenCalledOnce()
      await vi.advanceTimersByTimeAsync(5000)
      expect(heard).toHaveLength(1)
    })
    it('can be stopped', async () => {
      vi.useFakeTimers()
      const tone = new VoiceTone(layers, { run: async () => ({ numbers: [1, 1], ums: 0, melody: null }) })
      const ready = vi.fn()
      tone.learnFrom({ rate, recent: () => hum }, ready)()
      await vi.advanceTimersByTimeAsync(20000)
      expect(tone.ordinary).toHaveLength(0)
      expect(ready).not.toHaveBeenCalled()
    })
  })
  it('counts an "um" the same way in a noisy room, which changes everything it hears', () => {
    const steady = new Float32Array(3 * rate).fill(0.2)
    const layer = { weights: [1, -1], offset: 0 } // One weight for a moment itself, one for the average of its three seconds.
    const rows = (noise) => Float32Array.from({ length: 150 }, (_, i) => (i >= 20 && i < 40 ? 9 : -9) + noise)
    expect(countUms(rows(0), steady, layer)).toBe(1)
    expect(countUms(rows(30), steady, layer)).toBe(1)
    expect(countUms(rows(-30), steady, layer)).toBe(1)
  })
  it('counts an "um", but not a short moment that sounds like one', () => {
    const layer = { weights: [1, 0], offset: 0 }
    const rows = (...parts) => Float32Array.from({ length: 150 }, (_, i) => (parts.some(([from, to]) => i >= from && i < to) ? 9 : -9))
    const steady = new Float32Array(3 * rate).fill(0.2)
    expect(countUms(rows([20, 40], [90, 115]), steady, layer)).toBe(2)
    expect(countUms(rows([20, 24]), steady, layer)).toBe(0)
    expect(countUms(rows([130, 150]), steady, layer)).toBe(1)
    expect(countUms(rows([20, 40]), steady.map((v, i) => (i < 1.2 * rate ? 0 : v)), layer)).toBe(0) // Silence.
  })
  it('makes the picture of the sound that the speech model expects', () => {
    const mel = logMel(hum)
    expect(mel).toHaveLength(80 * 300)
    const band = (m) => mel[m * 300 + 150]
    const loudest = Array.from({ length: 80 }, (_, m) => m).reduce((best, m) => (band(m) > band(best) ? m : best))
    expect(loudest).toBe(26) // 1,000 Hz
    expect(Math.max(...mel) - Math.min(...mel)).toBeLessThanOrEqual(2.001)
  })
  it('sums up only the moments with speech in them', () => {
    const half = Float32Array.from({ length: 3 * rate }, (_, i) => (i < 1.5 * rate ? hum[i] || 0.1 : 0))
    const rows = Float32Array.from({ length: 150 }, (_, i) => (i >= 75 ? 100 : i % 2))
    const [mean, spread] = summarise(rows, half.map((v) => (v ? 0.2 : 0)))
    expect(mean).toBeLessThan(1)
    expect(spread).toBeLessThan(1)
  })
})

it('lists names in plain English', () => {
  expect([[], ['A'], ['A', 'B'], ['A', 'B', 'C']].map(listNames)).toEqual(['', 'A', 'A and B', 'A, B and C'])
})

describe('the parts told in an answer', () => {
  const answer = (kind, more) => ({ id: 7, category: 'Teamwork', kind, reached: true, ...more })
  const story = { situation: true, action: true, result: false }

  it('are counted for an example and for a reason', () => {
    expect(partsTold(answer('behavioural', { story }))).toEqual({ id: 7, name: 'Teamwork', told: 2, all: 3 })
    expect(partsTold(answer('motivation', { points: [{ cover: 'covered' }, { cover: 'missed' }] }))).toMatchObject({ told: 1, all: 2 })
  })

  it('are left out where nothing is counted', () => {
    expect(partsTold(answer('introduction', { story }))).toBeNull()
    expect(partsTold(answer('technical', { points: [{ cover: 'covered' }], story: null }))).toBeNull()
    expect(partsTold(answer('behavioural', { story, reached: false }))).toBeNull()
  })
})

describe('the last few readings of a face', () => {
  const happy = [0.01, 0.99, 0, 0, 0, 0, 0]
  const angry = [0.3, 0.05, 0, 0, 0.65, 0, 0]
  const clearest = (shares) => shares.indexOf(Math.max(...shares))

  it('stop saying happy soon after a smile', () => {
    expect(clearest(recent([happy, happy, angry]))).toBe(1)
    expect(clearest(recent([happy, angry, angry]))).toBe(4)
  })

  it('still add up to one when there are fewer', () => {
    expect(recent([happy])).toEqual(happy)
    expect(recent([happy, angry]).reduce((s, v) => s + v)).toBeCloseTo(1)
  })
})
