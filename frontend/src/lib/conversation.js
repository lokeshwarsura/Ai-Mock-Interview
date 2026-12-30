import { AnswerRecorder, readFaces } from './recorder'
import { speechSupported } from './speech'

export const MAX_ANSWER_SECONDS = 180
export const READY_SECONDS = 5
const NUDGE = 'Take your time. Hint and Explain can help you start, and Skip goes to the next question.'
const NO_DRAFTS = { load: () => '', save() {}, clear() {} }

/**
 * Runs the interview, one question at a time:
 * ready -> listening (or typing) -> busy -> listening ... -> leaving
 * Buttons and spoken requests such as "can I have a hint" do the same things. `failed` waits for retry().
 * Each step checks that it hasn't been replaced.
 */
export class Conversation {
  constructor({ interview, mic, camera, tone, send, help, addTo, finish, cameraStopped = async () => {}, onChange, handsFree = false, drafts = NO_DRAFTS, readyMs = READY_SECONDS * 1000, Recorder = AnswerRecorder, canListen = speechSupported }) {
    Object.assign(this, { mic, camera, tone, send, help, addTo, finish, cameraStopped, onChange, drafts, readyMs, Recorder })
    this.habit = { pause: 0 }
    this.faces = []
    this.answers = interview.answers
    this.step = 0
    this.misses = 0
    this.state = {
      phase: 'ready',
      caption: '', // the question on the screen
      log: [], // the answers so far: { question, answer }
      heard: '', // the answer in progress, spoken or typed
      seconds: 0,
      notice: '',
      error: '',
      typing: !(mic && canListen),
      canListen: Boolean(mic && canListen),
      handsFree, // go on by itself when the answer is over
      ending: false, // about to take the silence as the end of the answer
      question: null,
      number: 0,
      total: 0,
      chances: null, // how often the camera may still stop, once it has stopped
    }
    this.stops = interview.camera_stops ?? 0
    this.stopsAllowed = interview.camera_stops_allowed ?? 3
    if (this.stops) this.state.chances = this.stopsAllowed - this.stops
  }

  set(changes) {
    this.state = { ...this.state, ...changes }
    this.onChange(this.state)
  }

  get question() {
    return this.answers.find((a) => !a.submitted)
  }

  /** True when leaving now would interrupt an answer. */
  get hasUnsent() {
    return Boolean(this.state.heard.trim())
  }

  setDraft(heard) {
    this.set({ heard })
    if (!this.adding) this.drafts.save(this.question.id, heard)
  }

  /** A few seconds to settle before the first question. The camera learns how their face usually looks meanwhile. */
  async start() {
    this.answers.filter((a) => a.submitted).forEach((a) => this.drafts.clear(a.id))
    const step = ++this.step
    this.set({ phase: 'ready' })
    await new Promise((resolve) => {
      this.begin = resolve
      this.countdown = setTimeout(resolve, this.readyMs)
    })
    clearTimeout(this.countdown)
    if (step === this.step) this.ask()
  }

  ask(notice = '') {
    this.faces = []
    const main = this.answers.filter((a) => !a.follow_up)
    const parent = this.question.follow_up ? this.answers[this.answers.indexOf(this.question) - 1] : this.question
    this.set({ question: this.question, number: main.indexOf(parent) + 1, total: main.length, seconds: 0 })
    const heard = this.drafts.load(this.question.id)
    let { typing } = this.state
    if (heard && !typing) {
      typing = this.backToVoice = true
    } else if (!heard && this.backToVoice) {
      typing = this.backToVoice = false
    }
    this.set({ heard, typing })
    this.takeAnswer(heard ? 'Your unsent answer was kept. Check it, then send it.' : notice)
  }

  /**
   * The camera is needed throughout. Without it the interview waits, and keeps what was said so far.
   * Each stop is counted, and the last one allowed suspends the interview.
   */
  async loseCamera() {
    this.camera = null
    this.stopLooking?.()
    if (!this.question || this.suspended) return
    this.blocked = true
    this.stops += 1
    this.set({ chances: Math.max(0, this.stopsAllowed - this.stops) })
    if (this.stops >= this.stopsAllowed) return this.suspend()
    this.cameraStopped(this.stops).catch(() => {}) // The next one also carries the count.
    if (!['listening', 'typing'].includes(this.state.phase)) return // It waits before the next answer instead.
    this.step += 1
    const pausing = this.recorder?.pause()
    this.set({ phase: 'blocked', ending: false })
    await pausing
  }

  /** Sends the answer in progress, so it counts in the report, then closes the interview for good. */
  async suspend() {
    this.suspended = true
    this.step += 1
    this.begin?.()
    this.set({ phase: 'suspending', ending: false, error: '', notice: '' })
    const { recorder, adding, question } = this
    this.recorder = this.adding = null
    await this.sending?.catch(() => {})
    if (question === this.question) {
      let answer = recorder ? await recorder.finish() : await this.finishing
      answer ??= { transcript: this.state.heard.trim(), ...(this.state.typing && readFaces(this.faces, this.typedBefore)) }
      if (answer.transcript) await (adding ? this.addTo(adding.id, answer) : this.send(question.id, answer)).then(() => this.drafts.clear(question.id), () => {})
    }
    await this.closeSuspended()
  }

  async closeSuspended() {
    this.retry = () => this.closeSuspended()
    try {
      await this.cameraStopped(this.stops)
      this.set({ phase: 'suspended', error: '' })
    } catch (e) {
      this.set({ phase: 'failed', error: e.message })
    }
  }

  async cameraBack(camera) {
    if (this.suspended) return
    this.camera = camera
    this.blocked = false
    if (this.recorder) {
      this.recorder.camera = camera
      await this.recorder.pause()
    }
    if (this.state.phase === 'blocked' && !this.blocked) this.takeAnswer(this.state.notice)
  }

  /** Reads the face while they type. */
  watchTyping() {
    this.stopLooking?.()
    this.typedBefore = this.camera // Still needed to read these looks when that camera is gone.
    const from = performance.now() - (this.faces.at(-1)?.t ?? 0) * 1000
    this.stopLooking = this.camera?.watch((look) => this.faces.push({ ...look, t: (performance.now() - from) / 1000 }))
  }

  takeAnswer(notice = '') {
    this.set({ caption: this.asked, notice })
    if (this.blocked) {
      this.set({ phase: 'blocked' })
      return
    }
    if (this.state.typing) {
      this.watchTyping()
      this.set({ phase: 'typing' })
      return
    }
    this.stopLooking?.()
    this.recorder ??= new this.Recorder({
      mic: this.mic,
      camera: this.camera,
      tone: this.tone,
      onText: (heard) => this.setDraft(heard),
      onSeconds: (seconds) => {
        if (seconds !== this.state.seconds) this.set({ seconds })
        if (seconds >= MAX_ANSWER_SECONDS) this.done({ interrupted: true })
      },
      habit: this.habit,
      onTurn: (event) => this.turn(event),
      onFatal: () => this.type("Your browser's speech recognition stopped, so type the rest of your answer."),
    })
    try {
      this.recorder.listen()
      this.set({ phase: 'listening' })
    } catch {
      this.type("Speech recognition couldn't start, so type your answer.")
    }
  }

  /** Something the listener noticed: the end of the answer, a long silence, or a spoken request. */
  turn(event) {
    if (this.state.phase !== 'listening') return
    if (event === 'nudge') return this.set({ notice: NUDGE })
    if (event.want) return this.request(event)
    if (!this.state.handsFree) return
    if (event === 'end') return this.done()
    this.set({ ending: event === 'ending' })
  }

  setHandsFree(handsFree) {
    this.set({ handsFree, ending: false })
  }

  /** Does what the person asked for out loud. The words they asked it with are not part of the answer. */
  request({ want, rest }) {
    if (want === 'unfinished' && this.last && !this.adding) return this.goBack()
    if (this.adding && ['skip', 'explain', 'hint'].includes(want)) return this.done()
    if (want === 'skip') return this.skip()
    if (want === 'done') return this.done({ said: rest })
    if (want === 'explain' || want === 'hint') return this.askForHelp(want, rest)
    if (want === 'wait') this.recorder.turns?.giveTime()
    return this.tidy(rest, want === 'wait' ? 'Take your time.' : want === 'repeat' ? 'The question is at the top of the page.' : '')
  }

  /** What is being answered right now: usually the question, or the one before when they had more to say. */
  get asked() {
    return (this.adding ?? this.question).question
  }

  /** A pause was taken for the end. They can go on with the previous answer, and get longer pauses from now on. */
  goBack() {
    this.adding = this.last
    this.habit.pause = Math.max(this.habit.pause, 5)
    return this.tidy('', 'You are back at your previous answer. What you say now is added to it.')
  }

  /** Takes the spoken request out of the answer, then goes on listening to the same answer. */
  async tidy(rest, notice) {
    const step = ++this.step
    this.set({ phase: 'busy', ending: false })
    const [text] = await Promise.all([notice, this.recorder.pause()])
    if (step !== this.step) return
    this.setDraft((this.recorder.heard = rest))
    this.takeAnswer(text)
  }

  /** `rest` is the answer without the spoken request. With a button there is none, so the answer just goes on. */
  async askForHelp(want, rest) {
    if (!['listening', 'typing'].includes(this.state.phase)) return
    if (this.adding) return this.set({ notice: 'Finish adding to your previous answer first.' })
    const { question } = this
    const help = this.help(question.id, want).then((r) => r.text, () => "That didn't load. Check your connection and try again.")
    if (rest !== undefined) return this.tidy(rest, help)
    const notice = await help
    if (question === this.question && ['listening', 'typing'].includes(this.state.phase)) this.set({ notice })
  }

  type(notice = '') {
    this.recorder?.cancel()
    this.recorder = null
    if (this.adding) {
      // What was heard so far belongs to the previous answer, not to the question they will type about.
      const transcript = this.state.heard.trim()
      if (transcript) this.addTo(this.adding.id, { transcript }).catch(() => {})
      this.adding = null
      this.setDraft('')
    }
    this.step += 1
    this.set({ phase: 'typing', typing: true, notice, ending: false, caption: this.question.question })
    this.watchTyping()
  }

  speakInstead() {
    this.step += 1
    this.setDraft('')
    this.set({ typing: false, seconds: 0 })
    this.takeAnswer()
  }

  /** `said` replaces what was heard, when the last words were only "that's all". */
  async done({ interrupted = false, said } = {}) {
    if (this.state.phase !== 'listening') return
    this.step += 1
    this.set({ phase: 'busy', ending: false, notice: '' })
    const recorder = this.recorder
    this.recorder = null
    this.finishing = recorder.finish()
    const answer = await this.finishing
    if (said) answer.transcript = answer.spoken_text = said
    if (this.disposed || this.suspended) return
    this.finishing = null
    if (this.adding) return this.addMore(answer)
    if (answer.transcript) {
      this.misses = 0
      await this.submit(answer, interrupted)
      return
    }
    this.misses += 1
    if (this.misses >= 2) {
      this.type("Your microphone isn't picking up any words, so type your answer.")
      return
    }
    this.takeAnswer("We didn't hear any words. Answer again, a little closer to your microphone.")
  }

  /** Adds what they said to the previous answer, then goes back to the open question. */
  async addMore(answer) {
    const { id } = this.adding
    this.adding = null
    this.setDraft('')
    let notice = ''
    if (answer.transcript) {
      const saved = await this.addTo(id, answer).then(() => true, () => false)
      if (this.disposed) return
      if (saved) this.set({ log: this.state.log.map((l, i, all) => (i === all.length - 1 ? { ...l, answer: `${l.answer} ${answer.transcript}` } : l)) })
      notice = saved ? 'Added to your previous answer.' : "That couldn't be added to your previous answer."
    }
    this.ask(notice)
  }

  sendTyped(text) {
    return this.submit({ transcript: text, ...readFaces(this.faces, this.typedBefore) })
  }

  skip() {
    if (!['listening', 'typing'].includes(this.state.phase)) return
    if (this.adding) return this.done() // They are still at the question before, so don't skip the open one.
    this.setDraft('')
    this.recorder?.cancel()
    this.recorder = null
    this.step += 1
    return this.submit({ transcript: '' })
  }

  async submit(answer, interrupted = false) {
    this.stopLooking?.()
    this.set({ phase: 'busy', error: '', notice: '' })
    this.retry = () => this.submit(answer, interrupted)
    const { id, question } = this.question
    if (answer.transcript) this.drafts.save(id, answer.transcript)
    let result
    try {
      this.sending = this.send(id, answer)
      result = await this.sending
    } catch (e) {
      if (!this.disposed && !this.suspended) this.set({ phase: 'failed', error: e.message })
      return
    }
    this.drafts.clear(id)
    if (this.disposed) return
    if (this.suspended) {
      this.answers = result.answers
      return
    }
    this.last = answer.transcript ? this.question : null
    this.answers = result.answers
    this.set({ heard: '', log: [...this.state.log, { question, answer: answer.transcript }] })
    if (this.question) {
      this.ask(interrupted ? 'Your last answer reached 3 minutes, so it was sent.' : '')
      return
    }
    this.set({ question: null })
    await this.leave()
  }

  async leave() {
    this.set({ phase: 'leaving', error: '' })
    this.retry = () => this.leave()
    try {
      await this.finish()
    } catch (e) {
      if (!this.disposed) this.set({ phase: 'failed', error: e.message })
    }
  }

  dispose() {
    this.stopLooking?.()
    clearTimeout(this.countdown)
    this.disposed = true
    this.step += 1
    this.onChange = () => {}
    this.recorder?.cancel()
  }
}
