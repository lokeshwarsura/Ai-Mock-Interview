import { bodyOf, handsOf, headOf, isFacing } from './body'
import { FACE_SIZE, FaceMood, UsualFace } from './faceMood'
import { GazeMap, pointOf } from './gaze'
import { isDark, PauseWatch } from './pictures'

const MEDIAPIPE = 'https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@1.5.0/wasm'
const MODELS = 'https://storage.googleapis.com/mediapipe-models'
const FACE_FINDER = `${MODELS}/face_landmarker/face_landmarker/float16/1/face_landmarker.task`
const BODY_FINDER = `${MODELS}/pose_landmarker/pose_landmarker_lite/float16/1/pose_landmarker_lite.task`
const HAND_FINDER = `${MODELS}/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task`
const LOOK_MS = 300
const MIN_LOOKS = 5

function boxAround(points) {
  const [xs, ys] = [points.map((p) => p.x), points.map((p) => p.y)]
  const [left, top] = [Math.min(...xs), Math.min(...ys)]
  return { left, top, width: Math.max(...xs) - left, height: Math.max(...ys) - top }
}

/**
 * The models that look at each picture. They take long to load, so this starts as soon as the interview page opens,
 * and a camera that comes back uses the same ones.
 */
export async function loadModels() {
  try {
    return await fetchModels()
  } catch (cause) {
    throw Object.assign(new Error('The face models could not be loaded.', { cause }), { name: 'ModelsNotLoaded' })
  }
}

async function fetchModels() {
  const { FaceLandmarker, FilesetResolver, HandLandmarker, PoseLandmarker } = await import('@mediapipe/tasks-vision')
  const files = await FilesetResolver.forVisionTasks(MEDIAPIPE)
  const parts = await Promise.allSettled([
    FaceLandmarker.createFromOptions(files, {
      baseOptions: { modelAssetPath: FACE_FINDER },
      runningMode: 'VIDEO',
      numFaces: 1,
      outputFacialTransformationMatrixes: true,
      outputFaceBlendshapes: true,
    }),
    // Everything else still works without the models for the shoulders and the hands.
    PoseLandmarker.createFromOptions(files, { baseOptions: { modelAssetPath: BODY_FINDER }, runningMode: 'VIDEO', numPoses: 1 }).catch(() => null),
    HandLandmarker.createFromOptions(files, { baseOptions: { modelAssetPath: HAND_FINDER }, runningMode: 'VIDEO', numHands: 2 }).catch(() => null),
    FaceMood.open(),
  ])
  const failed = parts.find((p) => p.status === 'rejected')
  if (failed) {
    parts.forEach((p) => p.value?.close()) // What did load would stay in memory.
    throw failed.reason
  }
  const [finder, body, hands, mood] = parts.map((p) => p.value)
  let closed = false
  const close = () => {
    if (closed) return
    closed = true
    finder.close()
    body?.close()
    hands?.close()
    mood.close()
  }
  return { finder, body, hands, mood, close }
}

/**
 * Watches the face, eyes and body while the camera is on, and tells its listeners what it sees.
 * It runs entirely in the browser. No picture is ever saved or sent anywhere.
 */
export class FaceCamera {
  /** `kept` are models that were loaded before, or a promise of them, if there are any. */
  static async open(kept) {
    if (!navigator.mediaDevices) throw new Error('unsupported')
    const camera = new FaceCamera()
    camera.stream = await navigator.mediaDevices.getUserMedia({ video: { width: 640, height: 480 } })
    // Unplugged, or blocked in the browser. Closing it ourselves doesn't count.
    camera.stream.getVideoTracks()[0].addEventListener('ended', () => camera.lose())
    try {
      camera.video = document.createElement('video')
      camera.video.muted = true
      camera.video.playsInline = true
      camera.video.srcObject = camera.stream
      await camera.video.play()
      camera.canvas = document.createElement('canvas')
      camera.canvas.width = camera.canvas.height = FACE_SIZE
      camera.pen = camera.canvas.getContext('2d', { willReadFrequently: true })
      camera.pen.imageSmoothingQuality = 'high'
      camera.models = (await kept) ?? (await loadModels())
      const { finder, body, hands, mood } = camera.models
      Object.assign(camera, { finder, body, hands, mood, face: new UsualFace(mood.layer.resting) })
    } catch (error) {
      camera.close()
      throw error
    }
    camera.loop = camera.keepLooking()
    return camera
  }

  constructor() {
    this.listeners = new Set()
    this.gaze = new GazeMap()
    this.turn = 0
  }

  /** Calls back with every look. Returns the function that stops it. */
  watch(listener) {
    this.listeners.add(listener)
    if (this.latest) listener(this.latest)
    return () => this.listeners.delete(listener)
  }

  lose() {
    if (this.closed || this.lost) return
    this.lost = true
    this.onLost?.()
  }

  /** A shutter, a switch, a cover or another app can stop the picture while the camera itself still counts as on. */
  checkPicture() {
    const [track] = this.stream.getVideoTracks()
    this.tiny ??= Object.assign(document.createElement('canvas'), { width: 16, height: 12 }).getContext('2d', { willReadFrequently: true })
    this.tiny.drawImage(this.video, 0, 0, 16, 12)
    const { data } = this.tiny.getImageData(0, 0, 16, 12)
    const now = { at: performance.now(), frame: this.video.currentTime, muted: track.muted, dark: isDark(data) }
    if (this.pause.update(now)) this.lose()
  }

  async keepLooking() {
    this.pause = new PauseWatch()
    while (!this.closed) {
      const started = performance.now()
      if (!document.hidden) this.checkPicture()
      else this.pause.reset() // A page in the background gets no pictures, which is not the camera's fault.
      try {
        this.latest = await this.look()
        if (!this.closed) this.listeners.forEach((tell) => tell(this.latest))
      } catch {
        // A dropped camera frame is not a reading.
      }
      const used = performance.now() - started
      // On a slow computer it looks less often, so the page stays smooth.
      await new Promise((resolve) => setTimeout(resolve, Math.max(LOOK_MS - used, used)))
    }
  }

  /** What is known about this person's eyes and face, for a camera that replaces this one in the middle of an interview. */
  get learned() {
    return { gaze: this.gaze, face: this.face }
  }

  adopt({ gaze, face }) {
    Object.assign(this, { gaze, face })
  }

  /**
   * Face, eyes, expression and body in this frame. `point` is where on the screen the eyes are, for this camera's `gaze`
   * to judge, and `scores` say what is on the face, for its `face` to judge. The expression and the hands take turns with
   * the shoulders, so no look takes long.
   */
  async look() {
    this.turn += 1
    const now = performance.now()
    const found = this.finder.detectForVideo(this.video, now)
    const matrix = found.facialTransformationMatrixes?.[0]?.data
    const points = found.faceLandmarks?.[0]
    const look = { turn: this.turn, inFrame: Boolean(matrix && points), facing: false, point: null, scores: null, body: null, hands: null }
    const aspect = this.video.videoWidth / this.video.videoHeight
    if (points) this.box = boxAround(points)
    if (this.turn % 2 === 0) {
      const person = this.body?.detectForVideo(this.video, now).landmarks?.[0]
      look.body = person ? bodyOf(person, aspect) : null
    } else if (this.hands) {
      // A hand in front of the face can hide it, so where it was last will do.
      look.hands = handsOf(this.hands.detectForVideo(this.video, now).landmarks, this.box, aspect)
    }
    if (!look.inFrame) return look
    look.facing = isFacing(headOf(matrix))
    const movements = Object.fromEntries((found.faceBlendshapes?.[0]?.categories ?? []).map((c) => [c.categoryName, c.score]))
    if (found.faceBlendshapes?.[0]) look.point = pointOf(matrix, movements, points, aspect)
    if (look.point) this.gaze.see(look.point, now)
    if (look.facing && this.turn % 2) { // Not from a face turned away.
      look.scores = await this.scoreFace(this.box, movements)
      this.face.see(look.scores)
    }
    return look
  }

  scoreFace(box, movements) {
    const { videoWidth: w, videoHeight: h } = this.video
    const size = Math.max(box.width * w, box.height * h) * 1.1
    const x = (box.left + box.width / 2) * w - size / 2
    const y = (box.top + box.height / 2) * h - size / 2
    this.pen.drawImage(this.video, x, y, size, size, 0, 0, FACE_SIZE, FACE_SIZE)
    return this.mood.score(this.pen.getImageData(0, 0, FACE_SIZE, FACE_SIZE).data, movements)
  }

  /** Stops this camera and passes its models on once the last look is over. */
  handOver() {
    const { models } = this
    this.models = null
    this.close()
    return this.loop.then(() => models)
  }

  close() {
    this.closed = true
    this.listeners.clear()
    this.stream.getTracks().forEach((track) => track.stop())
    // A look may still be running, and closing a model in use crashes it.
    const { models } = this
    setTimeout(() => models?.close(), 1500)
  }
}

export function summariseCamera(looks) {
  if (looks.length < MIN_LOOKS) return {}
  const share = (key) => looks.filter((l) => l[key]).length / looks.length
  return { in_frame: share('inFrame'), facing_screen: share('facing') }
}
