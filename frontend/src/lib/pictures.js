const PAUSED_MS = 4000
const BLACK = 14 // Out of 255. A dim room is well above this, a covered lens is below.
const FLAT = 5

/** True for the plain black picture of a covered or switched-off camera, from RGBA pixels. */
export function isDark(pixels) {
  let low = 255
  let high = 0
  let sum = 0
  for (let i = 0; i < pixels.length; i += 4) {
    const grey = 0.299 * pixels[i] + 0.587 * pixels[i + 1] + 0.114 * pixels[i + 2]
    low = Math.min(low, grey)
    high = Math.max(high, grey)
    sum += grey
  }
  return sum / (pixels.length / 4) < BLACK && high - low < FLAT
}

/** Notices a camera that is on but shows nothing new: muted, frozen or covered for a few seconds. */
export class PauseWatch {
  reset() {
    this.since = null
    this.frame = null
  }

  /** `now`: { at: ms, frame: the time of the current frame, muted, dark }. True once the picture has been gone too long. */
  update({ at, frame, muted, dark }) {
    const gone = muted || dark || frame === this.frame
    this.frame = frame
    if (!gone) this.since = null
    else this.since ??= at
    return this.since !== null && this.since !== undefined && at - this.since >= PAUSED_MS
  }
}
