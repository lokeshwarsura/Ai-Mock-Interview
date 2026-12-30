import { CircleAlert } from 'lucide-react'
import { Link } from 'react-router-dom'

export function Wordmark({ to = '/' }) {
  return (
    <Link to={to} className="wordmark">
      <svg viewBox="0 0 32 32" aria-hidden="true">
        <path d="M4 3h24v19H15l-7 7v-7H4z" fill="currentColor" />
        <path d="M10 12.5h12" stroke="var(--gold)" strokeWidth="4" />
      </svg>
      Interview practice
    </Link>
  )
}

export function ErrorNote({ children, onRetry }) {
  if (!children) return null
  return (
    <div className="note note-bad" role="alert">
      <CircleAlert aria-hidden="true" />
      <p>{children}</p>
      {onRetry && (
        <button type="button" className="link" onClick={onRetry}>
          Try again
        </button>
      )}
    </div>
  )
}

export const Loading = ({ children = 'Loading' }) => (
  <p className="loading" role="status">
    {children}
  </p>
)

/** A 0-100 score as a bar with its number. `null` says so instead of showing a zero. */
export function Bar({ score, label, tone = '' }) {
  if (score === null || score === undefined) return <span className="bar-none">{label ?? 'Not measured'}</span>
  return (
    <span className={`bar ${tone}`}>
      <span style={{ '--share': score / 100 }} />
      <b>{score}</b>
    </span>
  )
}
