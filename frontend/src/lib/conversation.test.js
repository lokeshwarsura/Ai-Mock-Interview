import { describe, expect, it } from 'vitest'
import { Conversation, MAX_ANSWER_SECONDS } from './conversation'
import { UsualFace } from './faceMood'

const q = (id, extra = {}) => ({ id, question: `Q${id}`, submitted: false, follow_up: false, ...extra })
const settle = () => new Promise((r) => setTimeout(r, 0))

function setup({ answers = [q(1), q(2)], heard = ['hello'], reply, ...rest } = {}) {
  const log = { sent: [], finished: 0, recorders: [] }
  class Recorder {
    constructor(options) {
      Object.assign(this, options)
      log.recorders.push(this)
    }
    listen() {}
    pause() { return Promise.resolve() }
    cancel() { this.cancelled = true }
    finish() { return Promise.resolve({ transcript: heard.length > 1 ? heard.shift() : heard[0] }) }
  }
  let current = answers
  const talk = new Conversation({
    interview: { answers },
    mic: {}, canListen: true, handsFree: true, readyMs: 0, Recorder, onChange() {},
    send: async (id, answer) => {
      log.sent.push([id, answer.transcript])
      current = reply?.(id, current) ?? current.map((a) => (a.id === id ? { ...a, submitted: true } : a))
      return { answers: current }
    },
    finish: async () => { log.finished += 1 },
    ...rest,
  })
  return { talk, log }
}

describe('conversation', () => {
  it('asks, listens, goes on, and finishes after the last answer', async () => {
    const { talk, log } = setup()
    await talk.start()
    expect(talk.state).toMatchObject({ phase: 'listening', caption: 'Q1', number: 1 })
    await talk.done()
    expect(talk.state).toMatchObject({ phase: 'listening', caption: 'Q2', number: 2, notice: '' })
    await talk.done()
    expect(log.finished).toBe(1)
    expect(talk.state).toMatchObject({ phase: 'leaving', question: null })
    expect(talk.state.log).toEqual([{ question: 'Q1', answer: 'hello' }, { question: 'Q2', answer: 'hello' }])
  })
  it('gives a moment to get ready, and lets them start at once', async () => {
    const { talk } = setup({ readyMs: 60_000 })
    const started = talk.start()
    expect(talk.state.phase).toBe('ready')
    talk.begin()
    await started
    expect(talk.state.phase).toBe('listening')
  })
  it('asks a follow-up next, without changing the question number', async () => {
    const { talk } = setup({
      reply: (id, list) => (id === 1 ? [{ ...list[0], submitted: true }, q(9, { follow_up: true }), list[1]] : undefined),
    })
    await talk.start()
    await talk.done()
    expect(talk.state).toMatchObject({ caption: 'Q9', number: 1, total: 2 })
  })
  it('asks again when nothing was heard, then offers typing', async () => {
    const { talk, log } = setup({ heard: [''] })
    await talk.start()
    await talk.done()
    expect(talk.state).toMatchObject({ phase: 'listening', caption: 'Q1' })
    expect(talk.state.notice).toMatch(/didn't hear any words/)
    await talk.done()
    expect(talk.state.phase).toBe('typing')
    expect(log.sent).toEqual([])
  })
  it('steps in when an answer runs too long, once', async () => {
    const { talk, log } = setup()
    await talk.start()
    log.recorders[0].onSeconds(MAX_ANSWER_SECONDS)
    log.recorders[0].onSeconds(MAX_ANSWER_SECONDS + 1)
    await settle()
    expect(log.sent).toEqual([[1, 'hello']])
    expect(talk.state).toMatchObject({ caption: 'Q2' })
    expect(talk.state.notice).toMatch(/reached 3 minutes/)
  })
  it('keeps the answer when sending fails, and retries it', async () => {
    let fail = true
    const { talk, log } = setup({
      send: async (id, a) => {
        if (fail) throw new Error('offline')
        log.sent.push(a.transcript)
        return { answers: [q(1, { submitted: true }), q(2)] }
      },
    })
    await talk.start()
    await talk.done()
    expect(talk.state).toMatchObject({ phase: 'failed', error: 'offline' })
    fail = false
    await talk.retry()
    expect(log.sent).toEqual(['hello'])
    expect(talk.state.phase).toBe('listening')
  })
  it('switches to typing when speech recognition breaks, keeping the words', async () => {
    const { talk, log } = setup()
    await talk.start()
    log.recorders[0].onText('half an answer')
    log.recorders[0].onFatal()
    expect(talk.state).toMatchObject({ phase: 'typing', heard: 'half an answer' })
  })
  it('stops everything when the person leaves', async () => {
    const { talk, log } = setup()
    await talk.start()
    talk.dispose()
    expect(log.recorders[0].cancelled).toBe(true)
  })
})

describe('an answer that has not been sent', () => {
  const memory = (kept = {}) => ({
    kept,
    load: (id) => kept[id] ?? '',
    save: (id, text) => { if (text.trim()) kept[id] = text; else delete kept[id] },
    clear: (id) => { delete kept[id] },
  })

  it('is kept while speaking and typing, and forgotten once sent', async () => {
    const drafts = memory()
    const { talk, log } = setup({ drafts })
    await talk.start()
    expect(talk.hasUnsent).toBe(false)
    log.recorders[0].onText('half of my')
    expect(drafts.kept).toEqual({ 1: 'half of my' })
    talk.type()
    talk.setDraft('half of my answer')
    expect(drafts.kept).toEqual({ 1: 'half of my answer' })
    expect(talk.hasUnsent).toBe(true)
    await talk.sendTyped('half of my answer')
    expect(drafts.kept).toEqual({})
    expect(talk.hasUnsent).toBe(false)
  })
  it('stays kept when sending fails, and is forgotten if it arrives after leaving', async () => {
    const drafts = memory()
    let deliver
    const { talk } = setup({ drafts, send: async () => { throw new Error('offline') } })
    await talk.start()
    await talk.done()
    expect(talk.state.phase).toBe('failed')
    expect(drafts.kept).toEqual({ 1: 'hello' })
    talk.send = () => new Promise((resolve) => (deliver = resolve))
    const sending = talk.retry()
    talk.dispose()
    deliver({ answers: [] })
    await sending
    expect(drafts.kept).toEqual({})
  })
  it('comes back as text to check, then voice carries on', async () => {
    const drafts = memory({ 2: 'what I said' })
    const { talk } = setup({ drafts, answers: [q(1, { submitted: true }), q(2), q(3)] })
    await talk.start()
    expect(talk.state).toMatchObject({ phase: 'typing', heard: 'what I said' })
    expect(talk.state.notice).toMatch(/kept/)
    await talk.sendTyped('what I said')
    expect(talk.state).toMatchObject({ phase: 'listening', heard: '', notice: '' })
  })
  it('is dropped by Skip and by speaking instead', async () => {
    const drafts = memory()
    const { talk, log } = setup({ drafts })
    await talk.start()
    talk.type()
    talk.setDraft('typed')
    talk.speakInstead()
    expect(drafts.kept).toEqual({})
    log.recorders.at(-1).onText('spoken')
    await talk.skip()
    expect(log.sent).toEqual([[1, '']])
    expect(drafts.kept).toEqual({})
  })
  it('never skips a question that is not being answered', async () => {
    const { talk, log } = setup()
    await talk.start()
    talk.set({ phase: 'busy' })
    await talk.skip()
    expect(log.sent).toEqual([])
  })
  it('does not reopen the microphone when someone leaves during a spoken request', async () => {
    const { talk, log } = setup()
    await talk.start()
    let stopped
    let listens = 0
    log.recorders[0].pause = () => new Promise((resolve) => (stopped = resolve))
    log.recorders[0].listen = () => (listens += 1)
    const repeating = talk.request({ want: 'repeat', rest: '' })
    await settle()
    talk.dispose()
    stopped()
    await repeating
    expect(listens).toBe(0)
  })
})

describe('hands-free', () => {
  it('ends the turn when the answer is over, unless that is switched off', async () => {
    const { talk, log } = setup()
    await talk.start()
    log.recorders[0].onTurn('ending')
    expect(talk.state.ending).toBe(true)
    log.recorders[0].onTurn('end')
    await settle()
    expect(log.sent).toEqual([[1, 'hello']])
    talk.setHandsFree(false)
    log.recorders[1].onTurn('end')
    await settle()
    expect(log.sent).toHaveLength(1)
  })
  it('takes a spoken request out of the answer and goes on with it', async () => {
    const { talk, log } = setup()
    await talk.start()
    log.recorders[0].onText('it is a tool can you repeat the question')
    log.recorders[0].onTurn({ want: 'repeat', rest: 'it is a tool' })
    await settle()
    expect(talk.state).toMatchObject({ phase: 'listening', caption: 'Q1', heard: 'it is a tool' })
    expect(talk.state.notice).toMatch(/top of the page/)
    expect(log.recorders).toHaveLength(1)
    expect(log.recorders[0].heard).toBe('it is a tool')
  })
  it('shows hints and explanations, by voice or button, without losing the answer', async () => {
    const asked = []
    const { talk, log } = setup({ help: async (id, want) => { asked.push([id, want]); if (want === 'hint') return { text: 'Think of speed.' }; throw new Error('offline') } })
    await talk.start()
    log.recorders[0].onTurn({ want: 'hint', rest: 'it is' })
    await settle()
    expect(talk.state).toMatchObject({ phase: 'listening', caption: 'Q1', notice: 'Think of speed.', heard: 'it is' })
    await talk.askForHelp('explain')
    expect(talk.state).toMatchObject({ phase: 'listening', heard: 'it is' })
    expect(talk.state.notice).toMatch(/didn't load/)
    talk.type()
    await talk.askForHelp('hint')
    expect(talk.state).toMatchObject({ phase: 'typing', notice: 'Think of speed.', heard: 'it is' })
    expect(asked).toEqual([[1, 'hint'], [1, 'explain'], [1, 'hint']])
    expect(log.recorders).toHaveLength(1)
  })
  it('skips when asked, and sends only the answer when they say that is all', async () => {
    const { talk, log } = setup()
    await talk.start()
    log.recorders[0].onTurn({ want: 'skip', rest: '' })
    await settle()
    log.recorders[1].onTurn({ want: 'done', rest: 'the answer' })
    await settle()
    expect(log.sent).toEqual([[1, ''], [2, 'the answer']])
  })
  it('goes back when it cut someone off, adds the rest to that answer, then asks the open question again', async () => {
    const added = []
    const heard = ['first part', 'the rest', 'second']
    const { talk, log } = setup({ heard, addTo: async (id, a) => added.push([id, a.transcript]) })
    await talk.start()
    await talk.done()
    expect(talk.state.caption).toBe('Q2')
    log.recorders[1].onTurn({ want: 'unfinished', rest: '' })
    await settle()
    expect(talk.state).toMatchObject({ phase: 'listening', caption: 'Q1' })
    expect(talk.habit.pause).toBe(5)
    log.recorders[1].onTurn('end')
    await settle()
    expect(added).toEqual([[1, 'the rest']])
    expect(talk.state).toMatchObject({ caption: 'Q2', notice: 'Added to your previous answer.' })
    expect(talk.state.log).toEqual([{ question: 'Q1', answer: 'first part the rest' }])
    log.recorders[2].onTurn('end')
    await settle()
    expect(log.sent).toEqual([[1, 'first part'], [2, 'second']])
  })
  it('never skips or fills in the open question while they add to the one before', async () => {
    const added = []
    const { talk, log } = setup({ heard: ['first part', 'the rest'], addTo: async (id, a) => added.push([id, a.transcript]) })
    await talk.start()
    await talk.done()
    log.recorders[1].onTurn({ want: 'unfinished', rest: '' })
    await settle()
    talk.skip()
    await settle()
    expect(added).toEqual([[1, 'the rest']])
    expect(log.sent).toEqual([[1, 'first part']])
    expect(talk.state.caption).toBe('Q2')
    log.recorders.at(-1).onTurn({ want: 'unfinished', rest: '' })
    await settle()
    talk.setDraft('one more thing')
    talk.type()
    expect(added.at(-1)).toEqual([1, 'one more thing'])
    expect(talk.state).toMatchObject({ phase: 'typing', heard: '', caption: 'Q2' })
  })
  it('waits while the camera is off, and goes on where it stopped', async () => {
    const camera = { watch: () => () => {} }
    const { talk, log } = setup({ camera })
    await talk.start()
    await talk.loseCamera()
    expect(talk.state).toMatchObject({ phase: 'blocked', caption: 'Q1' })
    log.recorders[0].onTurn('end') // Too late: nothing is sent while it waits.
    await settle()
    expect(log.sent).toEqual([])
    const next = { ...camera }
    await talk.cameraBack(next)
    expect(talk.state).toMatchObject({ phase: 'listening', caption: 'Q1' })
    expect(log.recorders).toHaveLength(1)
    expect(log.recorders[0].camera).toBe(next)
  })
  describe('when the camera keeps stopping', () => {
    const camera = { watch: () => () => {} }
    const stopping = (extra = {}) => {
      const stops = []
      return { stops, ...setup({ camera, cameraStopped: async (n) => { stops.push(n) }, ...extra }) }
    }
    it('warns twice, then sends the answer in progress and suspends the interview', async () => {
      const { talk, log, stops } = stopping()
      await talk.start()
      expect(talk.state.chances).toBeNull()
      for (const chances of [2, 1]) {
        await talk.loseCamera()
        expect(talk.state).toMatchObject({ phase: 'blocked', chances })
        await talk.cameraBack(camera)
        expect(talk.state.phase).toBe('listening')
      }
      await talk.loseCamera()
      expect(talk.state).toMatchObject({ phase: 'suspended', chances: 0 })
      expect(stops).toEqual([1, 2, 3])
      expect(log.sent).toEqual([[1, 'hello']])
      expect(log.finished).toBe(0)
      await talk.cameraBack(camera)
      expect(talk.state.phase).toBe('suspended')
    })
    it('remembers earlier stops after the page was reloaded', async () => {
      const { talk, stops } = stopping({ interview: { answers: [q(1)], camera_stops: 2, camera_stops_allowed: 3 } })
      expect(talk.state.chances).toBe(1)
      await talk.start()
      await talk.loseCamera()
      expect(talk.state.phase).toBe('suspended')
      expect(stops).toEqual([3])
    })
    it('sends what was typed so far, and does not send an answer twice', async () => {
      const { talk, log } = stopping({ canListen: false })
      await talk.start()
      talk.setDraft('half typed')
      talk.stops = 2
      await talk.loseCamera()
      expect(log.sent).toEqual([[1, 'half typed']])
      const other = stopping()
      await other.talk.start()
      other.talk.stops = 2
      const sending = other.talk.done()
      await other.talk.loseCamera()
      await sending
      expect(other.log.sent).toEqual([[1, 'hello']])
      expect(other.talk.state.phase).toBe('suspended')
      expect(other.talk.state.caption).toBe('Q1')
    })
    it('lets them try again when the server could not be told', async () => {
      let up = false
      const { talk } = stopping({ cameraStopped: async () => { if (!up) throw new Error('offline') } })
      await talk.start()
      await talk.loseCamera() // A lost message is no reason to stop.
      expect(talk.state.phase).toBe('blocked')
      talk.stops = 2
      await talk.loseCamera()
      expect(talk.state).toMatchObject({ phase: 'failed', error: 'offline' })
      up = true
      await talk.retry()
      expect(talk.state.phase).toBe('suspended')
    })
    it('does not count a camera that goes off after the last answer', async () => {
      const { talk, stops } = stopping()
      await talk.start()
      await talk.done()
      await talk.done()
      await talk.loseCamera()
      expect(stops).toEqual([])
    })
  })
  it('does not start listening when the camera went off while they were getting ready', async () => {
    const { talk } = setup({ readyMs: 60_000, camera: { watch: () => () => {} } })
    const started = talk.start()
    await talk.loseCamera()
    talk.begin()
    await started
    expect(talk.state).toMatchObject({ phase: 'blocked', caption: 'Q1' })
  })
  it('reads the face during a typed answer, but not the eyes', async () => {
    let look
    let sent
    const face = new UsualFace([4, 0, 0, 0, 0, 0, 0])
    const camera = { face, watch: (f) => ((look = f), () => (look = null)) }
    const { talk } = setup({ camera, canListen: false, send: async (id, a) => ((sent = a), { answers: [{ ...q(1), submitted: true }, q(2)] }) })
    await talk.start()
    look({ facing: true, scores: [0, 9, 0, 0, 0, 0, 0], point: { x: 0, y: 60 } })
    await talk.sendTyped('typed')
    expect(sent).toMatchObject({ transcript: 'typed', expressions: [0, 1, 0, 0, 0, 0, 0] })
    expect(sent.timeline[0]).not.toHaveProperty('eyes')
    expect(sent.eyes).toBeUndefined()
    sent = null
    talk.setDraft('half typed')
    look({ facing: true, scores: [0, 9, 0, 0, 0, 0, 0] })
    talk.stops = 2
    await talk.loseCamera() // The third stop: the camera is gone, and what it knew about this face is still needed.
    expect(sent).toMatchObject({ transcript: 'half typed', expressions: [0, 1, 0, 0, 0, 0, 0] })
  })
})
