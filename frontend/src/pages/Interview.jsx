import { CameraOff } from 'lucide-react'
import { useCallback, useEffect, useRef, useState } from 'react'
import { Navigate, useNavigate, useParams } from 'react-router-dom'
import InterviewRoom from '../components/InterviewRoom'
import Lobby from '../components/Lobby'
import Preview from '../components/Preview'
import { ErrorNote, Loading, Wordmark } from '../components/Ui'
import { api } from '../lib/api'
import { useAuth } from '../lib/auth'
import { FaceCamera, loadModels } from '../lib/camera'
import { Conversation } from '../lib/conversation'
import { draftsFor } from '../lib/drafts'
import { plural } from '../lib/format'
import { speechSupported } from '../lib/speech'
import { VoiceTone } from '../lib/voiceTone'

const HANDS_FREE = 'interview-practice-hands-free'

function Progress({ number, total, over }) {
  return (
    <div className="progress">
      <span>{over ? 'All questions answered' : `Question ${number} of ${total}`}</span>
      <ol aria-hidden="true">
        {Array.from({ length: total }, (_, i) => (
          <li key={i} className={i + 1 < number || over ? 'past' : i + 1 === number ? 'now' : ''} />
        ))}
      </ol>
    </div>
  )
}

export default function Interview() {
  const { id } = useParams()
  const { user } = useAuth()
  const navigate = useNavigate()
  const [interview, setInterview] = useState(null)
  const [error, setError] = useState('')
  const [talk, setTalk] = useState(null)
  const [state, setState] = useState(null)
  const [mic, setMic] = useState(null)
  const [camera, setCamera] = useState(null)
  const [tone, setTone] = useState(null)
  const open = useRef({ mic: null, camera: null, tone: null, talk: null, models: null, voice: null, mounted: false })

  // People look at what they click, so every click tells where the screen is for their eyes.
  useEffect(() => {
    const clicked = (e) => e.detail > 0 && e.target.closest?.('button, a, summary, textarea') && open.current.camera?.gaze.clicked(e)
    document.addEventListener('click', clicked, true)
    return () => document.removeEventListener('click', clicked, true)
  }, [])

  const load = useCallback(
    () =>
      api(`/interviews/${id}`).then(
        (data) => {
          setInterview(data)
          setError('')
        },
        (e) => setError(e.message),
      ),
    [id],
  )
  useEffect(() => {
    load()
  }, [load])

  useEffect(() => {
    const held = open.current
    held.mounted = true
    return () => {
      held.mounted = false
      held.talk?.dispose()
      held.mic?.close()
      held.camera?.close()
      held.tone?.close()
      held.models?.then((models) => models?.close())
      held.voice?.then((voice) => voice?.close())
      held.talk = held.mic = held.camera = held.tone = held.models = held.voice = null
    }
  }, [])

  // The models are tens of megabytes, so they load while the person reads the page instead of after a click.
  const waiting = interview && !interview.finished && interview.answers.some((a) => !a.submitted)
  useEffect(() => {
    const held = open.current
    if (!waiting) return
    if (!held.camera) held.models ??= loadModels().catch(() => null)
    if (speechSupported && !held.tone) held.voice ??= VoiceTone.open().catch(() => null)
  }, [waiting])

  const openCamera = () => FaceCamera.open(open.current.models)
  const openTone = async () => {
    const ready = await open.current.voice
    open.current.voice = null
    return ready ?? VoiceTone.open()
  }

  // Replaces a device, closing the old one, or the new one if the person has already left.
  const keep = useCallback((name, set, device) => {
    open.current[name]?.close()
    open.current[name] = null
    if (!open.current.mounted) {
      device?.close()
      return
    }
    open.current[name] = device
    set(device)
  }, [])

  const changeCamera = (device) => {
    if (!device && open.current.camera) open.current.models = open.current.camera.handOver()
    if (device) {
      open.current.models = null // This camera has them now.
      if (open.current.learned && open.current.talk) device.adopt(open.current.learned)
      device.onLost = () => {
        open.current.learned = device.learned
        open.current.models = device.handOver()
        keep('camera', setCamera, null)
        open.current.talk?.loseCamera()
      }
    }
    keep('camera', setCamera, device)
    if (device && open.current.camera === device) open.current.talk?.cameraBack(device)
  }

  const finish = async () => {
    await api(`/interviews/${id}/finish`, { method: 'POST' })
    navigate(`/report/${id}`, { replace: true })
  }

  function start() {
    const conversation = new Conversation({
      interview,
      mic,
      camera,
      tone,
      send: (answerId, body) => api(`/interviews/${id}/answers/${answerId}`, { method: 'POST', body }),
      addTo: (answerId, body) => api(`/interviews/${id}/answers/${answerId}/more`, { method: 'POST', body }),
      help: (answerId, want) => api(`/interviews/${id}/answers/${answerId}/help`, { method: 'POST', body: { want } }),
      finish,
      cameraStopped: (number) => api(`/interviews/${id}/camera-stopped`, { method: 'POST', body: { number } }),
      drafts: draftsFor(user.email),
      handsFree: localStorage.getItem(HANDS_FREE) === 'on',
      onChange: setState,
    })
    open.current.talk = conversation
    setTalk(conversation)
    conversation.start()
    window.scrollTo(0, 0)
  }

  if (interview?.finished) return <Navigate to={`/report/${id}`} replace />
  const allAnswered = interview?.answers.every((a) => a.submitted)
  const live = Boolean(talk && state)
  const closed = state?.phase === 'suspended'
  return (
    <div className="session">
      <header className="session-bar">
        <Wordmark to="/interview" />
        {interview && <p>{interview.title}</p>}
        {live && state.total > 0 && !closed && <Progress number={state.number} total={state.total} over={!state.question} />}
      </header>
      <main className="session-main">
        <ErrorNote onRetry={load}>{error}</ErrorNote>
        {!interview && !error && <Loading />}
        {live && <InterviewRoom id={id} talk={talk} state={state} mic={mic} camera={camera} openCamera={openCamera} onCamera={changeCamera} onHandsFree={(on) => localStorage.setItem(HANDS_FREE, on ? 'on' : 'off')} />}
        {!live && allAnswered && (
          <section className="lobby">
            <h1>All questions answered</h1>
            <button type="button" className="button button-large" onClick={() => finish().catch((e) => setError(e.message))}>
              See your report
            </button>
          </section>
        )}
        {!live && interview && !allAnswered && (
          <Lobby
            questions={interview.answers.filter((a) => !a.follow_up).length}
            cameraStops={interview.camera_stops}
            cameraStopsAllowed={interview.camera_stops_allowed}
            mic={mic}
            camera={camera}
            tone={tone}
            openCamera={openCamera}
            openTone={openTone}
            onMic={(device) => keep('mic', setMic, device)}
            onCamera={changeCamera}
            onTone={(model) => keep('tone', setTone, model)}
            onReady={start}
          />
        )}
      </main>
      {!allAnswered && !closed && (
        <aside className="session-side" aria-label="Your camera">
          {camera ? (
            <Preview camera={camera} helpful={live} />
          ) : (
            <div className="camera-off">
              <CameraOff aria-hidden="true" />
              <p>Your camera is off</p>
            </div>
          )}
          {camera && live && state.chances !== null && <p className="chances">{plural(state.chances, 'attempt')} left if the camera stops again</p>}
        </aside>
      )}
    </div>
  )
}
