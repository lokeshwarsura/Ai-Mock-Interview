import { Camera, CircleCheck, Mic } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import { describeDeviceError, Microphone } from '../lib/devices'
import { plural } from '../lib/format'
import { speechSupported } from '../lib/speech'
import LevelMeter from './LevelMeter'
import { ErrorNote } from './Ui'

const ORDER = { 1: 'first', 2: 'second', 3: 'third', 4: 'fourth' }

/** Listens to one read-aloud line, so later readings compare the person with themselves. */
function VoiceCheck({ mic, tone, onDone }) {
  useEffect(() => tone.learnFrom(mic, onDone), [mic, tone, onDone])
  return (
    <div className="voice-check">
      <p>Read this aloud in your normal voice:</p>
      <blockquote>
        "I'm getting ready for my interview today. This is how I sound when I'm relaxed and talking to someone I know, with nothing to prove and
        plenty of time."
      </blockquote>
      <LevelMeter mic={mic} />
    </div>
  )
}

export default function Lobby({ questions, cameraStops, cameraStopsAllowed, mic, camera, tone, openCamera, openTone, onMic, onCamera, onTone, onReady }) {
  const [errors, setErrors] = useState({})
  const [busy, setBusy] = useState('')
  const [checked, setChecked] = useState(false)
  const [seenBy, setSeenBy] = useState(null)
  useEffect(() => camera?.watch((look) => look.inFrame && setSeenBy(camera)), [camera])
  const faceSeen = Boolean(camera) && seenBy === camera
  const finishCheck = useCallback(() => setChecked(true), [])

  async function open(name, action) {
    setBusy(name)
    setErrors((e) => ({ ...e, [name]: '' }))
    try {
      await action()
    } catch (e) {
      setErrors((all) => ({ ...all, [name]: describeDeviceError(e, name) }))
    }
    setBusy('')
  }

  return (
    <section className="lobby">
      <h1>Before you start</h1>
      <p className="muted">
        {questions} questions, one at a time. Read each one, then {speechSupported ? 'speak or type your answer' : 'type your answer'}.
      </p>
      <div className="lobby-step">
        <h2>
          <Mic aria-hidden="true" /> Microphone
        </h2>
        {!speechSupported ? (
          <p>This browser can't turn speech into text, so you'll type your answers. Use Chrome or Edge to speak them.</p>
        ) : !mic ? (
          <>
            <p>Your browser turns speech into text and may send the sound to its own provider, such as Google, to do it.</p>
            <button
              type="button"
              className="button"
              disabled={busy !== ''}
              onClick={() =>
                open('microphone', async () => {
                  onMic(await Microphone.open())
                  onTone(await openTone().catch(() => null))
                })
              }
            >
              {busy === 'microphone' ? 'Turning on' : 'Turn on microphone'}
            </button>
          </>
        ) : tone && !checked ? (
          <VoiceCheck mic={mic} tone={tone} onDone={finishCheck} />
        ) : (
          <>
            <p className="ready">
              <CircleCheck aria-hidden="true" /> {tone ? 'Got it. Your voice is ready to be compared.' : 'On.'}
            </p>
            <LevelMeter mic={mic} />
          </>
        )}
        <ErrorNote>{errors.microphone}</ErrorNote>
      </div>

      <div className="lobby-step">
        <h2>
          <Camera aria-hidden="true" /> Camera
        </h2>
        <p>
          {camera ? 'On. Sit in good light, far enough back that your shoulders and hands show.' : 'Needed for the whole interview.'} Your face, eyes and body language are
          read in the background, and you see the result only in your report. Pictures stay in this browser and are never saved.
        </p>
        <p className="camera-rule">
          Keep it on. {cameraStops ? `It has already stopped ${plural(cameraStops, 'time')} in this interview.` : `If it stops, you get ${plural(cameraStopsAllowed - 1, 'warning')}.`} The{' '}
          {ORDER[cameraStopsAllowed]} time it stops, the interview is suspended.
        </p>
        <button type="button" className={camera ? 'button-plain' : 'button'} disabled={busy !== ''} onClick={() => (camera ? onCamera(null) : open('camera', async () => onCamera(await openCamera())))}>
          {busy === 'camera' ? 'Turning on, this can take a minute' : camera ? 'Turn off camera' : 'Turn on camera'}
        </button>
        <ErrorNote>{errors.camera}</ErrorNote>
      </div>

      {!faceSeen && <p className="lobby-need">{camera ? "We can't see your face yet. Sit in good light, facing the camera." : 'Turn on your camera to start.'}</p>}
      <button type="button" className={mic || !speechSupported ? 'button button-large' : 'button-plain button-large'} disabled={busy !== '' || !faceSeen} onClick={onReady}>
        {mic ? 'Start the interview' : 'Start and type my answers'}
      </button>
    </section>
  )
}
