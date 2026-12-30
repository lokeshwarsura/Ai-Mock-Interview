import { useState } from 'react'
import { Link, useLocation } from 'react-router-dom'
import { ErrorNote, Loading, Wordmark } from '../components/Ui'
import { useAuth } from '../lib/auth'

export default function AuthPage({ mode }) {
  const { enter, expired } = useAuth()
  const location = useLocation()
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const signup = mode === 'signup'
  const hello = expired ? 'Your session ended. Log in to continue.' : 'Welcome back. Your reports are waiting.'

  async function submit(event) {
    event.preventDefault()
    const body = Object.fromEntries(new FormData(event.currentTarget))
    setBusy(true)
    setError('')
    try {
      await enter(signup ? '/auth/register' : '/auth/login', body)
    } catch (e) {
      setError(e.message)
      setBusy(false)
    }
  }

  return (
    <div className="auth">
      <main>
        <Wordmark />
        <div className="auth-form">
          <h1>{signup ? 'Create an account' : 'Log in'}</h1>
          <p className="muted">{signup ? 'Next, you add your resume.' : hello}</p>
          <form onSubmit={submit} className="form">
            {signup && (
              <label>
                Name
                <input name="name" autoComplete="name" required maxLength={80} />
              </label>
            )}
            <label>
              Email
              <input name="email" type="email" autoComplete="email" required maxLength={254} />
            </label>
            <label>
              Password
              <input
                name="password"
                type="password"
                required
                minLength={signup ? 8 : undefined}
                maxLength={128}
                autoComplete={signup ? 'new-password' : 'current-password'}
                aria-describedby={signup ? 'password-help' : undefined}
              />
              {signup && <small id="password-help">At least 8 characters. There's no password reset yet, so keep it safe.</small>}
            </label>
            <ErrorNote>{error}</ErrorNote>
            <button className="button" disabled={busy}>
              {signup ? 'Create an account' : 'Log in'}
            </button>
            {busy && <Loading>One moment</Loading>}
          </form>
          <p>
            {signup ? 'Already have an account? ' : 'New here? '}
            <Link to={signup ? '/login' : '/signup'} state={location.state}>
              {signup ? 'Log in' : 'Create an account'}
            </Link>
          </p>
        </div>
      </main>
    </div>
  )
}
