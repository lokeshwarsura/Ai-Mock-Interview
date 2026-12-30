const KEEP_SECONDS = 8
// The sound as it is. The cleaning that browsers do by default makes loud parts louder, and takes much of the speech in a noisy room for silence.
const SOUND = { autoGainControl: false, echoCancellation: false, noiseSuppression: false, channelCount: 1 }
const TAP = `registerProcessor('tap', class extends AudioWorkletProcessor {
  process([input]) { if (input[0]) this.port.postMessage(input[0].slice()); return true }
})`

export function describeDeviceError(error, device) {
  if (error?.name === 'NotAllowedError') {
    return `Your browser is blocking the ${device}. Allow it in the address bar, then try again.`
  }
  if (error?.name === 'NotFoundError') return `No ${device} found. Connect one, then try again.`
  if (error?.name === 'NotReadableError') return `Another app is using your ${device}. Close it, then try again.`
  if (error?.name === 'ModelsNotLoaded') return "Your camera works, but the files that read your face couldn't be downloaded. Check your connection, then try again."
  return `Your ${device} can't be used in this browser.`
}

/** Keeps the last few seconds of sound in memory, so its tone can be read. It is never saved or sent. */
export class Microphone {
  static async open() {
    if (!navigator.mediaDevices) throw new Error('unsupported')
    const mic = new Microphone()
    mic.stream = await navigator.mediaDevices.getUserMedia({ audio: SOUND })
    mic.context = new AudioContext()
    await mic.context.resume()
    mic.analyser = mic.context.createAnalyser()
    mic.analyser.fftSize = 2048 // About as long as the time between two looks at the level.
    const source = mic.context.createMediaStreamSource(mic.stream)
    source.connect(mic.analyser)
    mic.buffer = new Float32Array(mic.analyser.fftSize)
    mic.rate = mic.context.sampleRate
    mic.kept = new Float32Array(mic.rate * KEEP_SECONDS)
    mic.written = 0
    const code = URL.createObjectURL(new Blob([TAP], { type: 'text/javascript' }))
    try {
      await mic.context.audioWorklet.addModule(code)
      const tap = new AudioWorkletNode(mic.context, 'tap', { numberOfOutputs: 0 })
      tap.port.onmessage = ({ data }) => {
        for (const v of data) mic.kept[mic.written++ % mic.kept.length] = v
      }
      source.connect(tap)
    } catch {
      // Tone just isn't measured then. Speaking and pauses still work.
    }
    URL.revokeObjectURL(code)
    return mic
  }

  /** Loudness right now, as RMS from 0 to 1. */
  level() {
    this.analyser.getFloatTimeDomainData(this.buffer)
    return Math.sqrt(this.buffer.reduce((sum, v) => sum + v * v, 0) / this.buffer.length)
  }

  /** The latest seconds of sound, or null if that much hasn't been heard yet. */
  recent(seconds) {
    const n = Math.floor(seconds * this.rate)
    if (this.written < n) return null
    return Float32Array.from({ length: n }, (_, i) => this.kept[(this.written - n + i) % this.kept.length])
  }

  close() {
    this.stream.getTracks().forEach((track) => track.stop())
    this.context.close()
  }
}
