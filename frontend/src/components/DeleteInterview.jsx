import { useState } from 'react'
import { api } from '../lib/api'
import { ErrorNote } from './Ui'

export default function DeleteInterview({ id, onDeleted }) {
  const [asking, setAsking] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function remove() {
    setBusy(true)
    setError('')
    try {
      await api(`/interviews/${id}`, { method: 'DELETE' })
      onDeleted()
    } catch (e) {
      setError(e.message)
      setBusy(false)
    }
  }

  if (!asking) {
    return (
      <button type="button" className="link link-quiet" onClick={() => setAsking(true)}>
        Delete
      </button>
    )
  }
  return (
    <div className="ask-inline">
      <span>Delete this interview for good?</span>
      <button type="button" className="button-plain danger" onClick={remove} disabled={busy}>
        Delete interview
      </button>
      <button type="button" className="button-plain" onClick={() => setAsking(false)} disabled={busy}>
        Keep it
      </button>
      <ErrorNote>{error}</ErrorNote>
    </div>
  )
}
