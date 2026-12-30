const RESTARTS = 3

/** A model that runs in a Web Worker: send it an input, get a promise of its output. */
export class ModelWorker {
  /** `make` creates the worker. Resolves once the worker has said that its model is loaded. */
  static async open(make) {
    const model = new ModelWorker()
    model.make = make
    model.waiting = new Map()
    model.count = 0
    model.restarts = 0
    await model.start()
    return model
  }

  start() {
    this.crashed = false
    const worker = this.make()
    this.worker = worker
    return new Promise((resolve, reject) => {
      const fail = (message) => {
        const reason = message || 'The model stopped.'
        if (this.worker === worker) this.crashed = true
        worker.terminate()
        this.giveUp(reason)
        reject(new Error(reason))
      }
      worker.onerror = (event) => fail(event.message)
      worker.onmessage = ({ data: { id, ready, output, error } }) => {
        if (ready) return resolve()
        if (!id) return fail(error)
        const answer = this.waiting.get(id)
        this.waiting.delete(id)
        if (!answer) return
        if (output) answer.resolve(output)
        else answer.reject(new Error(error))
      }
    })
  }

  /** After a crash, such as too little memory, the next input starts the worker again, a few times at most. */
  async run(input) {
    if (this.closed) throw new Error('The model was closed.')
    if (this.crashed && !this.starting) {
      if (this.restarts >= RESTARTS) throw new Error('The model keeps stopping.')
      this.restarts += 1
      this.starting = this.start().finally(() => (this.starting = null))
    }
    if (this.starting) await this.starting
    if (this.closed) throw new Error('The model was closed.')
    this.count += 1
    const id = this.count
    return new Promise((resolve, reject) => {
      this.waiting.set(id, { resolve, reject })
      this.worker.postMessage({ id, input })
    })
  }

  /** What it was still working on fails, so nobody waits for an answer that can't come. */
  giveUp(reason) {
    this.waiting.forEach(({ reject }) => reject(new Error(reason)))
    this.waiting.clear()
  }

  close() {
    this.closed = true
    this.worker.terminate()
    this.giveUp('The model was closed.')
  }
}
