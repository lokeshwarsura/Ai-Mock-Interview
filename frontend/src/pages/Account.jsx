import { useState } from 'react'
import { PageHead } from '../components/Shell'
import { ErrorNote } from '../components/Ui'
import { api } from '../lib/api'
import { useAuth } from '../lib/auth'

export default function Account() {
  const { user, logOut, forget } = useAuth()
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function remove(event) {
    event.preventDefault()
    const { password } = Object.fromEntries(new FormData(event.currentTarget))
    setBusy(true)
    setError('')
    try {
      await api('/auth/delete-account', { method: 'POST', body: { password } })
      forget()
    } catch (e) {
      setError(e.message)
      setBusy(false)
    }
  }

  return (
    <>
      <PageHead title="Your account">Your account and your data.</PageHead>
      <div className="settings">
        <section>
          <h2>Profile</h2>
          <dl className="facts">
            <div>
              <dt>Name</dt>
              <dd>{user.name}</dd>
            </div>
            <div>
              <dt>Email</dt>
              <dd>{user.email}</dd>
            </div>
          </dl>
          <button type="button" className="button-plain" onClick={logOut}>
            Log out
          </button>
        </section>
        <section>
          <h2>What we keep</h2>
          <ul className="plain">
            <li>The text of your answers and their scores.</li>
            <li>Your resume's file name, your skills, and the one line that shows you using each. Not the file.</li>
            <li>How calm, upbeat, tense or low your voice and face seemed, as numbers. Never the sound or the pictures.</li>
          </ul>
        </section>
        <section className="card-danger">
          <h2>Delete account</h2>
          <p>This removes your account, resume details, interviews and scores for good.</p>
          <form className="form" onSubmit={remove}>
            <label>
              Password
              <input name="password" type="password" autoComplete="current-password" required maxLength={128} />
            </label>
            <ErrorNote>{error}</ErrorNote>
            <button className="button-plain danger" disabled={busy}>
              Delete account
            </button>
          </form>
        </section>
      </div>
    </>
  )
}
