// Runs the speech model away from the page, so the page stays smooth while a voice is read.
import { env, InferenceSession, Tensor } from 'onnxruntime-web/wasm'
import wasm from 'onnxruntime-web/ort-wasm-simd-threaded.wasm?url'
import { melody } from './pitch'
import { countUms, logMel, summarise } from './tone'

env.wasm.numThreads = 1
env.wasm.wasmPaths = { wasm }
const loading = Promise.all([InferenceSession.create('/models/voice.onnx'), fetch('/models/voice.json').then((response) => response.json())])
loading.then(() => postMessage({ ready: true }), (error) => postMessage({ error: String(error) }))

onmessage = async ({ data: { id, input: signal } }) => {
  try {
    const [session, { um }] = await loading
    const result = await session.run({ input_features: new Tensor('float32', logMel(signal), [1, 80, 300]) })
    const rows = result.numbers.data
    postMessage({ id, output: { numbers: summarise(rows, signal), ums: countUms(rows, signal, um), melody: melody(signal) } })
  } catch (error) {
    postMessage({ id, error: String(error) })
  }
}
