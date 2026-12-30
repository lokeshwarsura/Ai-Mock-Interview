import { CameraOff, CircleHelp, Keyboard, Lightbulb, Mic, SkipForward } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { READY_SECONDS } from '../lib/conversation'
import { describeDeviceError } from '../lib/devices'
import { formatClock, plural } from '../lib/format'
import LevelMeter from './LevelMeter'

const STATUS = {
  listening: 'Listening',
  typing: 'Type your answer',
  busy: 'One moment',
  failed: 'Not saved yet',
  blocked: 'Paused',
}

function Tool({ Icon, label, ...props }) {
  return (
    <button type="button" className="tool" {...props}>
      <Icon aria-hidden="true" /> {label}
    </button>
  )
}

const QUESTIONS = {
  skip: { text: "Skip this question? What you've answered so far will be deleted.", yes: 'Skip question' },
  speak: { text: 'Speak instead? What you typed will be deleted.', yes: 'Speak instead' },
  leave: { text: "Leave now? What you've answered so far is kept as text, and you can finish later.", yes: 'Leave interview' },
}

/** Asks before an answer in progress is interrupted. The safe choice comes first, so it gets the focus. */
function Confirm({ text, yes, onYes, onClose }) {
  const dialog = useRef(null)
  useEffect(() => {
    dialog.current.showModal()
  }, [])
  return (
    <dialog ref={dialog} className="ask" role="alertdialog" aria-labelledby="ask-text" onClose={onClose}>
      <p id="ask-text">{text}</p>
      <div className="actions">
        <button type="button" className="button" onClick={() => dialog.current.close()}>
          Keep answering
        </button>
        <button
          type="button"
          className="button-plain danger"
          onClick={() => {
            dialog.current.close()
            onYes()
          }}
        >
          {yes}
        </button>
      </div>
    </dialog>
  )
}

/** The interview needs the camera, so this stays until it is back. */
function CameraLost({ chances, openCamera, onCamera }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  async function restart() {
    setBusy(true)
    setError('')
    try {
      onCamera(await openCamera())
    } catch (e) {
      setError(describeDeviceError(e, 'camera'))
      setBusy(false)
    }
  }
  return (
    <div className="camera-warning" role="alert">
      <h2>
        <CameraOff aria-hidden="true" /> Your camera stopped
      </h2>
      <p>
        <strong>Only {plural(chances, 'attempt')} left</strong> before this interview is suspended.
      </p>
      <p>{error || 'Turn the camera back on to carry on. What you said so far is kept.'}</p>
      <button type="button" className="button" disabled={busy} onClick={restart}>
        {busy ? 'Turning on' : 'Turn on camera'}
      </button>
    </div>
  )
}

function Suspended({ id, stops }) {
  return (
    <div className="camera-warning" role="alert">
      <h1>Interview suspended</h1>
      <p>Your camera stopped {plural(stops, 'time')}, so this interview is closed. The answers you gave are saved and scored in your report.</p>
      <div className="actions">
        <Link to={`/report/${id}`} replace className="button">
          See your report
        </Link>
        <Link to="/interview" replace>
          Start a new interview
        </Link>
      </div>
    </div>
  )
}

function Ready({ camera, onStart }) {
  const [left, setLeft] = useState(READY_SECONDS)
  const line = useRef(null)
  useEffect(() => camera?.gaze.reading(line.current), [camera])
  useEffect(() => {
    const timer = setInterval(() => setLeft((n) => Math.max(1, n - 1)), 1000)
    return () => clearInterval(timer)
  }, [])
  return (
    <div className="get-ready">
      <h1>Get ready</h1>
      <p ref={line}>Take a slow breath and relax. Your first question appears in {left}.</p>
      <button type="button" className="button button-large" onClick={onStart}>
        Show the question now
      </button>
    </div>
  )
}

/** The question on top, the answer under it, and what can be done with it. */
export default function InterviewRoom({ id, talk, state, mic, camera, openCamera, onCamera, onHandsFree }) {
  const { phase, question, heard, seconds, number, total } = state
  const answering = phase === 'listening' || phase === 'typing'
  const navigate = useNavigate()
  // `step` ties the question to this turn: if the turn ends while it is open, it no longer applies.
  const [asking, setAsking] = useState(null)
  const answerBox = useRef(null)
  const heading = useRef(null)
  // They read a new question as soon as it appears, which tells where the screen is for their eyes.
  useEffect(() => (heading.current ? camera?.gaze.reading(heading.current) : undefined), [camera, state.caption])
  useEffect(() => {
    if (phase === 'listening' && answerBox.current) answerBox.current.scrollTop = answerBox.current.scrollHeight
  }, [phase, heard])

  if (phase === 'ready') return <Ready camera={camera} onStart={() => talk.begin()} />
  if (phase === 'suspended') return <Suspended id={id} stops={talk.stops} />
  if (phase === 'leaving' || phase === 'suspending') {
    return (
      <div className="get-ready" role="status">
        <h1>{phase === 'leaving' ? 'Preparing your report' : 'Saving your answers'}</h1>
      </div>
    )
  }
  const failed = phase === 'failed' && (
    <div className="room-notice" role="alert">
      <p>
        {state.error}
        {question && !talk.suspended && " Your answer is kept here until it's sent."}
      </p>
      <button type="button" className="button" onClick={() => talk.retry()}>
        Try again
      </button>
    </div>
  )
  if (!question) return failed || null

  const actions = { skip: () => talk.skip(), speak: () => talk.speakInstead(), leave: () => navigate('/interview') }
  const act = (name) => (talk.hasUnsent ? setAsking({ name, step: talk.step }) : actions[name]())
  const typing = state.typing && phase !== 'blocked'
  return (
    <div className="room">
      {question.follow_up && <p className="follow-up">Follow-up question</p>}
      <h1 ref={heading} className="question" aria-live="polite">
        {state.caption}
      </h1>
      {!camera && phase !== 'failed' && <CameraLost chances={state.chances} openCamera={openCamera} onCamera={onCamera} />}
      {failed}
      {state.notice && (
        <p className="room-notice" role="status">
          {state.notice}
        </p>
      )}

      <form
        className={`answer-box${phase === 'listening' ? ' answer-live' : ''}`}
        onSubmit={(e) => {
          e.preventDefault()
          if (phase === 'typing') talk.sendTyped(heard.trim())
          else talk.done()
        }}
      >
        <div className={`answer-status status-${phase}`} role="status">
          <span>{state.ending ? 'Finished? Keep talking to add more' : STATUS[phase]}</span>
          {phase === 'listening' && <LevelMeter mic={mic} />}
          {phase === 'listening' && <span role="timer">{formatClock(seconds)}</span>}
        </div>
        {typing ? (
          <label>
            <span className="sr-only">Your answer</span>
            <textarea rows={7} maxLength={12000} placeholder="Type your answer here" readOnly={phase !== 'typing'} value={heard} onChange={(e) => talk.setDraft(e.target.value)} />
          </label>
        ) : (
          <p ref={answerBox} className={`answer-heard${heard ? '' : ' answer-empty'}`}>
            {heard || 'Start speaking. Your words appear here.'}
          </p>
        )}
        <div className="answer-foot">
          <button className="button button-large" disabled={!answering || (phase === 'typing' && !heard.trim())}>
            {number === total ? 'Send answer' : 'Send and go on'}
          </button>
          {state.typing
            ? state.canListen && <Tool Icon={Mic} label="Speak instead" disabled={phase !== 'typing'} onClick={() => act('speak')} />
            : <Tool Icon={Keyboard} label="Type instead" disabled={phase !== 'listening'} onClick={() => talk.type()} />}
          <Tool Icon={Lightbulb} label="Hint" disabled={!answering} onClick={() => talk.askForHelp('hint')} />
          <Tool Icon={CircleHelp} label="Explain" disabled={!answering} onClick={() => talk.askForHelp('explain')} />
          <Tool Icon={SkipForward} label="Skip" disabled={!answering} onClick={() => act('skip')} />
        </div>
      </form>

      <div className="room-foot">
        {!state.typing && (
          <label className="check">
            <input
              type="checkbox"
              checked={state.handsFree}
              onChange={(e) => {
                talk.setHandsFree(e.target.checked)
                onHandsFree(e.target.checked)
              }}
            />
            Send my answer when I stop talking
          </label>
        )}
        <button type="button" className="link link-quiet" onClick={() => act('leave')}>
          Leave and finish later
        </button>
      </div>

      {state.log.length > 0 && (
        <details className="earlier">
          <summary>Your earlier answers ({state.log.length})</summary>
          <ol>
            {state.log.map((line, i) => (
              <li key={i}>
                <h3>{line.question}</h3>
                <p>{line.answer || 'Skipped.'}</p>
              </li>
            ))}
          </ol>
        </details>
      )}
      {asking?.step === talk.step && <Confirm {...QUESTIONS[asking.name]} onYes={actions[asking.name]} onClose={() => setAsking(null)} />}
    </div>
  )
}
