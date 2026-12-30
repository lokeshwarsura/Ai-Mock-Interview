import { describe, expect, it } from 'vitest'
import { patience, requestIn, TurnTaker } from './turns'

const LONG = 'i built the backend with two friends and the search was slow so i added an index and it took half the time and everyone was happy with it'

/** Plays [seconds, level, text] parts at 20 samples a second and lists what was noticed. Loud parts say their new words one by one. */
function play(turns, ...parts) {
  const noticed = []
  let t = 0
  turns.begin(0)
  for (const [seconds, level, text] of parts) {
    const known = turns.text.length
    for (const from = t; t < from + seconds; t += 0.05) {
      const said = level < 0.05 ? text : text.slice(0, known + Math.ceil((text.length - known) * ((t - from) / seconds)))
      const event = turns.update(t, level, said)
      if (event) noticed.push([event.want ?? event, Math.round(t)])
      if (event === 'end') return noticed
    }
  }
  return noticed
}

describe('knowing when an answer is over', () => {
  it('waits longer when a sentence is unfinished', () => {
    expect(patience(LONG)).toBeLessThan(patience('i used docker for it at my job'))
    expect(patience(`${LONG} and`)).toBe(7)
  })
  it('ends after a warning, and not while someone is thinking first', () => {
    expect(play(new TurnTaker(), [10, 0.002, ''], [5, 0.1, LONG], [9, 0.002, LONG])).toEqual([['ending', 17], ['end', 19]])
  })
  it('goes on when they add something', () => {
    const found = play(new TurnTaker(), [5, 0.1, LONG], [2.5, 0.002, LONG], [3, 0.1, `${LONG} and more`])
    expect(found.map((f) => f[0])).toEqual(['ending', 'more'])
  })
  it('hears that someone is still talking through a quiet microphone', () => {
    expect(play(new TurnTaker(), [0.5, 0.0004, ''], [3, 0.006, LONG], [9, 0.0004, LONG])).toEqual([['ending', 5], ['end', 7]])
  })
  it('does not wait for ever in a noisy room', () => {
    expect(play(new TurnTaker(), [5, 0.1, LONG], [9, 0.04, LONG]).at(-1)[0]).toBe('end')
  })
  it('learns from pauses that people go on from, and waits longer', () => {
    const habit = { pause: 0 }
    play(new TurnTaker(habit), [5, 0.1, LONG], [3, 0.002, LONG], [3, 0.1, `${LONG} and it was fun`])
    expect(habit.pause).toBeGreaterThan(2.5)
    const found = play(new TurnTaker(habit), [5, 0.1, LONG], [9, 0.002, LONG])
    expect(found.at(-1)).toEqual(['end', 9])
  })
  it('is not fooled by words that are only written down late', () => {
    const habit = { pause: 0 }
    play(new TurnTaker(habit), [5, 0.1, LONG], [3, 0.002, LONG], [1, 0.002, `${LONG} today`])
    expect(habit.pause).toBe(0)
  })
  it('offers help once when nothing is said, and gives more time when asked', () => {
    expect(play(new TurnTaker(), [60, 0.002, ''])).toEqual([['nudge', 15]])
    const turns = new TurnTaker()
    turns.giveTime()
    expect(play(turns, [60, 0.002, ''])).toEqual([['nudge', 40]])
  })
})

describe('spoken requests', () => {
  it.each([
    ['sorry can you repeat the question please', 'repeat', ''],
    ['can you say that again', 'repeat', ''],
    ['what do you mean by that', 'explain', ''],
    ["I don't understand the question.", 'explain', ''],
    ['can I have a hint', 'hint', ''],
    ['hmm give me a second to think', 'wait', ''],
    ["um I don't know", 'skip', ''],
    ['skip this question', 'skip', ''],
    ["let's move on", 'skip', ''],
    ["wait I wasn't finished", 'unfinished', ''],
    ['let me finish', 'unfinished', ''],
    ["it stores key value pairs that's all from me", 'done', 'it stores key value pairs'],
    ['it is a container um what was the question again', 'repeat', 'it is a container um'],
  ])('%s', (text, want, rest) => expect(requestIn(text)).toEqual({ want, rest }))
  it.each([
    'it lets the client repeat the request if the server fails',
    "i don't know much about it but it runs containers",
    'then we decided to skip the tests and move on to the release of the app',
    'i asked the client to explain the problem to the team',
    'when a user asks for a hint we show one',
    'it saves time because you hold on to the connection',
  ])('is not a request: %s', (text) => expect(requestIn(text)).toBeNull())
})
