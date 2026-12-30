/** The parts of a good example, in the order they are told. */
export const STORY = [
  ['situation', 'The situation'],
  ['action', 'What you did yourself'],
  ['result', 'What came of it'],
]

/** How many of the parts an interviewer listens for were in an answer about yourself. Null when none are counted. */
export function partsTold(a) {
  const parts = a.kind === 'motivation' ? a.points?.map((p) => p.cover === 'covered') : a.kind !== 'introduction' && a.story && STORY.map(([key]) => a.story[key])
  return a.reached && parts ? { id: a.id, name: a.category, all: parts.length, told: parts.filter(Boolean).length } : null
}
