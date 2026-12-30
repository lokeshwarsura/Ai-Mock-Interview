/** Decides, from the sound and the words, when someone has finished or wants something. */

const SILENCE = 0.003
const AUDIBLE = 0.15 // The share of someone's loudest that still counts as their voice. Microphones differ too much for one limit.
const REQUEST_AFTER = 1 // seconds of quiet before the last words count as a request
const WARN_BEFORE = 1.8
const NUDGE_AFTER = 15
const NOISE_LIMIT = 3 // Sound without new words for this long is a noisy room, not speech.
const EXTRA_TIME = 25
const LONGEST_WAIT = 9

const words = (text) => text.split(/\s+/).filter(Boolean).length
const please = '(?: please| again| one more time)*'
const that = '(?: (?:that|this|it|the question|this question|that question|this one|that one|the answer))?'
const end = (pattern) => new RegExp(`(?:^|\\s)(?:${pattern})[.?!\\s]*$`, 'i')
const whole = (pattern) => new RegExp(`^(?:(?:um+|uh+|er+|oh|well|so|okay|ok|no|yeah|sorry|honestly) )*(?:${pattern})(?: sorry)?[.?!\\s]*$`, 'i')

const REQUESTS = [
  ['unfinished', whole(`(?:wait|hold on|hang on|but|and)?\\s*(?:i (?:wasn['’]?t|was not|haven['’]?t|have not) (?:yet )?(?:done|finished)(?: yet)?|i['’]?m not (?:done|finished)(?: yet)?|let me finish|can i (?:add something|finish)(?: to that)?)${please}`)],
  ['repeat', whole(`pardon|sorry|what was that|come again`)],
  ['repeat', end(`(?:please )?(?:(?:can|could|would) you )?(?:please )?(?:repeat${that}|say (?:that|it|the question) again)${please}|what was the question${please}|i (?:didn['’]?t|did not) (?:hear|catch|get) (?:that|you|the question)`)],
  ['explain', end(`what do you mean(?: by (?:that|this))?|(?:can|could) you (?:please )?(?:explain|rephrase|clarify)${that}${please}|i (?:don['’]?t|do not|didn['’]?t) understand(?: (?:that|this|the|your) question| that| this| it)?`)],
  ['hint', end(`(?:can|could|may) (?:i|you) (?:please )?(?:have|get|give me) a (?:hint|clue)${please}|give me a (?:hint|clue)${please}|(?:a )?hint please`)],
  ['wait', end(`(?:please )?(?:give|allow) me (?:a|one|some) (?:moment|second|minute|sec|time)(?: to think)?${please}|let me think(?: about (?:it|that|this))?(?: for a (?:second|moment|minute))?|hold on(?: a (?:second|moment|minute))?`)],
  ['done', end(`i['’]?m (?:done|finished)|that['’]?s (?:all|it)(?: (?:from|for) me)?|that(?: is|['’]?s| would be) all(?: from me)?`)],
  ['skip', whole(`i (?:really )?(?:don['’]?t|do not) (?:really )?know(?: about)?${that}|(?:i have )?no idea|(?:(?:can|could) we |let['’]?s |i(?:['’]ll| will) |please )?(?:skip|pass)(?: on)?${that}${please}|(?:(?:can|could) we |let['’]?s )?(?:move on|go to the next(?: question| one)?)${please}|next(?: question)?${please}`)],
]

const ONLY_NOISES = /^(?:(?:um+|uh+|er+|hmm*|oh|well|so|okay|ok|sorry|wait|actually|please)[,.\s]*)*$/i

/** What the last words ask for, and the answer without them: { want, rest }. Null when they are just an answer. */
export function requestIn(text) {
  for (const [want, pattern] of REQUESTS) {
    const match = pattern.exec(text)
    if (!match) continue
    const rest = text.slice(0, match.index).trim()
    return { want, rest: ONLY_NOISES.test(rest) ? '' : rest }
  }
  return null
}

const UNFINISHED = /(?:^|\s)(?:and|or|but|so|because|cause|the|a|an|to|of|in|on|for|with|is|are|was|were|if|when|which|then|like|my|our|we|i|as|from|um+|uh+|er+)$/i

/** Seconds of quiet after which an answer is over. Someone who stops mid-sentence gets longer. */
export function patience(text) {
  if (UNFINISHED.test(text.trim())) return 7
  return words(text) >= 25 ? 3.5 : words(text) >= 8 ? 4.5 : 6
}

export class TurnTaker {
  /** `habit.pause` is the longest pause this person has made and then gone on from. It is shared by all their answers. */
  constructor(habit = { pause: 0 }) {
    this.habit = habit
    this.text = ''
    this.floor = Infinity
    this.top = 0
    this.extra = 0
  }

  /** Call when listening starts or starts again. `text` is what they had said before. */
  begin(now, text = '') {
    Object.assign(this, { text, textAt: now, loudAt: now, startedAt: now, ending: false, gap: 0 })
  }

  /** They asked for time to think. */
  giveTime() {
    this.extra = EXTRA_TIME
  }

  /** Returns 'end', 'ending' (about to end), 'more' (they went on), 'nudge', a request, or null. */
  update(now, level, text) {
    this.floor = Math.min(level, this.floor === Infinity ? level : this.floor * 1.002 + 1e-6)
    this.top = Math.max(level, this.top * 0.999)
    if (level > Math.max(SILENCE, this.floor * 3, this.top * AUDIBLE)) {
      const pause = now - Math.max(this.loudAt, this.textAt)
      if (pause > 1.5) this.gap = pause // Counted once words follow.
      this.loudAt = now
    }
    if (text !== this.text) {
      if (words(text) > words(this.text)) {
        if (this.text.trim() && this.gap) this.habit.pause = Math.max(this.habit.pause, Math.min(this.gap, LONGEST_WAIT - 1))
        this.gap = 0
      }
      this.text = text
      this.textAt = now
      this.extra = 0
      this.checked = false
    }
    const quiet = now - Math.max(this.textAt, Math.min(this.loudAt, this.textAt + NOISE_LIMIT))
    if (!text.trim()) {
      if (this.nudged || now - this.startedAt < NUDGE_AFTER + this.extra) return null
      this.nudged = true
      return 'nudge'
    }
    if (quiet >= REQUEST_AFTER && !this.checked) {
      this.checked = true
      const request = requestIn(text)
      if (request) return request
    }
    const left = Math.max(patience(text), this.habit.pause && this.habit.pause + 1) + this.extra - quiet
    if (left <= 0) return 'end'
    const ending = left <= WARN_BEFORE
    if (ending === this.ending) return null
    this.ending = ending
    return ending ? 'ending' : 'more'
  }
}
