import { describe, expect, it } from 'vitest'
import { isDark, PauseWatch } from './pictures'

const picture = (...greys) => greys.flatMap((g) => [g, g, g, 255])

describe('a paused camera', () => {
  it('knows a covered lens from a dim room', () => {
    expect(isDark(picture(2, 3, 2, 4))).toBe(true)
    expect(isDark(picture(8, 30, 12, 9))).toBe(false)
    expect(isDark(picture(200, 200, 200, 200))).toBe(false)
  })
  const run = (looks) => {
    const watch = new PauseWatch()
    return looks.map((look, i) => watch.update({ at: i * 1000, frame: i, muted: false, dark: false, ...look }))
  }
  it('waits four seconds, whatever the reason', () => {
    for (const gone of [{ muted: true }, { dark: true }, { frame: 7 }]) {
      const seen = run([{}, ...(gone.frame ? [gone] : []), ...Array(6).fill(gone)])
      expect(seen.indexOf(true)).toBe(gone.frame ? 6 : 5)
    }
  })
  it('forgives a short interruption', () => {
    expect(run([{}, { muted: true }, { muted: true }, {}, { muted: true }, { muted: true }])).not.toContain(true)
  })
  it('starts again after the page was in the background', () => {
    const watch = new PauseWatch()
    watch.update({ at: 0, frame: 1, muted: true })
    watch.reset()
    expect(watch.update({ at: 60000, frame: 1, muted: false, dark: false })).toBe(false)
  })
})
