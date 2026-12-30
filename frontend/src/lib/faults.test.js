import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { describeDeviceError, Microphone } from './devices'
import { ModelWorker } from './worker'

describe('a model in a worker', () => {
  async function open() {
    const made = []
    const opening = ModelWorker.open(() => {
      const worker = { sent: [], postMessage: (message) => worker.sent.push(message), terminate() {} }
      made.push(worker)
      return worker
    })
    made[0].onmessage({ data: { ready: true } })
    return { made, worker: made[0], model: await opening }
  }
  it('gives up on what it was reading when the worker crashes, so nothing waits forever', async () => {
    const { worker, model } = await open()
    const reading = model.run('sound')
    worker.onerror({ message: 'out of memory' })
    await expect(reading).rejects.toThrow('out of memory')
  })
  it('starts again for the next reading after a crash, but not for ever', async () => {
    const { made, model } = await open()
    made[0].onerror({ message: 'out of memory' })
    const reading = model.run('more')
    made[1].onmessage({ data: { ready: true } })
    await new Promise((r) => setTimeout(r))
    made[1].onmessage({ data: { id: made[1].sent[0].id, output: [1] } })
    expect(await reading).toEqual([1])
    for (let i = 1; i < 6; i++) {
      made.at(-1).onerror({ message: 'again' })
      const next = model.run('more')
      if (made.length > i + 1) made.at(-1).onmessage({ data: { ready: true } })
      next.catch(() => {})
      await new Promise((r) => setTimeout(r))
    }
    expect(made).toHaveLength(4)
    await expect(model.run('more')).rejects.toThrow('keeps stopping')
  })
  it('does the same when it is closed', async () => {
    const { model } = await open()
    const reading = model.run('sound')
    model.close()
    await expect(reading).rejects.toThrow()
  })
})

it('asks the browser for the sound as it is, because its cleaning takes soft speech and noise for silence', async () => {
  const getUserMedia = vi.fn().mockRejectedValue(new Error('stop here'))
  vi.stubGlobal('navigator', { mediaDevices: { getUserMedia } })
  await expect(Microphone.open()).rejects.toThrow('stop here')
  vi.unstubAllGlobals()
  expect(getUserMedia.mock.calls[0][0].audio).toMatchObject({ autoGainControl: false, echoCancellation: false, noiseSuppression: false })
})

describe('dictation', () => {
  let made
  beforeEach(() => {
    vi.useFakeTimers()
    vi.resetModules()
    made = []
    class Recognition {
      constructor() {
        this.starts = 0
        made.push(this)
      }
      start() {
        this.starts += 1
        this.onstart?.(this.starts)
      }
      stop() {
        this.onend()
      }
      abort() {}
    }
    vi.stubGlobal('window', { SpeechRecognition: Recognition })
    vi.stubGlobal('navigator', { language: 'en-GB' })
  })
  afterEach(() => {
    vi.useRealTimers()
    vi.unstubAllGlobals()
  })
  it('stops trying when the browser ends every session at once, such as with a second tab open', async () => {
    const { startDictation } = await import('./speech')
    const fatal = []
    startDictation({ onText() {}, onFatal: (why) => fatal.push(why) })
    for (let i = 0; i < 40 && !fatal.length; i++) {
      made[0].onend()
      await vi.advanceTimersByTimeAsync(400)
    }
    expect(fatal).toHaveLength(1)
    expect(made[0].starts).toBeLessThan(12)
  })
  it('keeps going through ordinary silences', async () => {
    const { startDictation } = await import('./speech')
    const fatal = []
    startDictation({ onText() {}, onFatal: (why) => fatal.push(why) })
    for (let i = 0; i < 30; i++) {
      await vi.advanceTimersByTimeAsync(8000)
      made[0].onend()
    }
    await vi.advanceTimersByTimeAsync(400)
    expect(fatal).toEqual([])
    expect(made[0].starts).toBe(31)
  })
  it('stops at once when asked to between two sessions', async () => {
    const { startDictation } = await import('./speech')
    const dictation = startDictation({ onText() {}, onFatal() {} })
    made[0].onresult({ results: [Object.assign([{ transcript: 'hello there' }], { isFinal: true })] })
    made[0].onend()
    const { starts } = made[0]
    made[0].stop = () => {} // Nothing is running, so the browser sends no end event.
    let text
    dictation.stop().then((said) => (text = said))
    await vi.advanceTimersByTimeAsync(starts > 1 ? 6000 : 0)
    expect(text).toBe('hello there')
  })
})

it('says so when the files that read the face could not be loaded', () => {
  expect(describeDeviceError(Object.assign(new Error('x'), { name: 'ModelsNotLoaded' }), 'camera')).toMatch(/connection/)
})
