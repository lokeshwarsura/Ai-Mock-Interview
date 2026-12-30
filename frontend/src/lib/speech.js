const Recognition = typeof window === 'undefined' ? undefined : window.SpeechRecognition || window.webkitSpeechRecognition
export const speechSupported = Boolean(Recognition)

const HARMLESS = new Set(['no-speech', 'aborted'])
const SHORT_MS = 1000 // A session that ends this soon was refused, not ended by a silence.
const REFUSALS = 6
const RETRY_MS = 300

/**
 * Continuous dictation. Browsers end a session after a silence, so it restarts
 * until stop() is called. stop() waits for the last words to arrive.
 * When every session ends at once, for example because another tab is listening, it gives up.
 */
export function startDictation({ onText, onFatal }) {
  let active = true
  let finished = ''
  let session = ''
  let resolveStop
  let startedAt
  let refused = 0
  let retry = null
  const recogniser = new Recognition()
  recogniser.continuous = true
  recogniser.interimResults = true
  recogniser.lang = navigator.language?.startsWith('en') ? navigator.language : 'en-US'

  const join = (a, b) => [a.trim(), b.trim()].filter(Boolean).join(' ')

  recogniser.onresult = (event) => {
    let final = ''
    let interim = ''
    for (const result of event.results) {
      if (result.isFinal) final = join(final, result[0].transcript)
      else interim = join(interim, result[0].transcript)
    }
    session = join(final, interim)
    onText(join(finished, session))
  }
  recogniser.onerror = (event) => {
    if (HARMLESS.has(event.error)) return
    active = false
    onFatal(event.error)
  }
  const start = () => {
    retry = null
    startedAt = performance.now()
    recogniser.start()
  }
  const restart = () => {
    try {
      start()
    } catch {
      active = false
      onFatal('restart-failed')
    }
  }
  recogniser.onend = () => {
    refused = session || performance.now() - startedAt >= SHORT_MS ? 0 : refused + 1
    finished = join(finished, session)
    session = ''
    if (!active) return resolveStop?.(finished)
    if (refused >= REFUSALS) {
      active = false
      onFatal('refused')
    } else if (refused) {
      retry = setTimeout(restart, RETRY_MS)
    } else {
      restart()
    }
  }
  start()

  return {
    stop() {
      active = false
      if (retry) {
        clearTimeout(retry) // Between two sessions there is nothing to wait for.
        return Promise.resolve(finished)
      }
      return new Promise((resolve) => {
        const done = () => resolve(join(finished, session))
        resolveStop = done
        setTimeout(done, 6000) // Last words can arrive late, and some browsers never send the end event.
        recogniser.stop()
      })
    },
    cancel() {
      active = false
      clearTimeout(retry)
      recogniser.onresult = recogniser.onerror = null
      recogniser.abort()
    },
  }
}
