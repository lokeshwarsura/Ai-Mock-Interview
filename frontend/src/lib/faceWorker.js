// Runs the two expression models away from the page, so the page stays smooth while a face is read.
import { env, InferenceSession, Tensor } from 'onnxruntime-web/wasm'
import wasm from 'onnxruntime-web/ort-wasm-simd-threaded.wasm?url'
import { enlarge, FACE_SIZE, toGrey } from './faceMood'

const FIRST = 64
const SECOND = 224
const MEAN = [0.485, 0.456, 0.406]
const SCALE = [0.229, 0.224, 0.225]

env.wasm.numThreads = 1
env.wasm.wasmPaths = { wasm }
const sessions = Promise.all(['face', 'face2'].map((name) => InferenceSession.create(`/models/${name}.onnx`)))
sessions.then(() => postMessage({ ready: true }), (error) => postMessage({ error: String(error) }))

async function run(session, data, shape) {
  const output = await session.run({ [session.inputNames[0]]: new Tensor('float32', data, shape) })
  return output[session.outputNames[0]].data
}

onmessage = async ({ data: { id, input: pixels } }) => {
  try {
    const [small, wide] = await sessions
    const grey = toGrey(pixels)
    const large = enlarge(grey, FACE_SIZE, SECOND)
    const colours = new Float32Array(3 * large.length)
    MEAN.forEach((mean, c) => large.forEach((v, i) => (colours[c * large.length + i] = (v / 255 - mean) / SCALE[c])))
    const first = await run(small, enlarge(grey, FACE_SIZE, FIRST), [1, 1, FIRST, FIRST])
    const second = await run(wide, colours, [1, 3, SECOND, SECOND])
    postMessage({ id, output: [...first].map((v, i) => v + second[i]) })
  } catch (error) {
    postMessage({ id, error: String(error) })
  }
}
