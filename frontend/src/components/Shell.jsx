import { Check, CircleUser, Lock } from 'lucide-react'
import { NavLink, Outlet, useLocation } from 'react-router-dom'
import { useAuth } from '../lib/auth'
import { ProgressContext } from '../lib/progress'
import { useLoad } from '../lib/useLoad'
import { ErrorNote, Loading, Wordmark } from './Ui'

/** The signed-in frame. The four steps are the way through the site, so each opens once the one before is done. */
export default function Shell() {
  const { user } = useAuth()
  const onReport = useLocation().pathname.startsWith('/report/')
  const resume = useLoad('/resumes/latest')
  const history = useLoad('/interviews')
  const error = resume.error || history.error
  const reload = () => Promise.all([resume.load(), history.load()])
  const ready = resume.loaded && history.loaded

  const report = history.data?.find((i) => i.finished)
  const steps = [
    { to: '/resume', label: 'Resume', open: true, done: Boolean(resume.data) },
    { to: '/skills', label: 'Skills', open: Boolean(resume.data), done: Boolean(resume.data?.confirmed) },
    { to: '/interview', label: 'Interview', open: Boolean(resume.data?.confirmed), done: Boolean(report) },
    { to: '/reports', label: 'Report', open: Boolean(report), done: false },
  ]

  return (
    <ProgressContext value={{ resume: resume.data, setResume: resume.setData, interviews: history.data ?? [], reload }}>
      <header className="top">
        <Wordmark to="/skills" />
        <nav className="steps" aria-label="Steps">
          <ol>
            {steps.map(({ to, label, open, done }, i) => (
              <li key={to}>
                {open ? (
                  <NavLink to={to} className={({ isActive }) => (isActive || (to === '/reports' && onReport) ? 'active' : '')}>
                    <span className="step-mark">{done ? <Check aria-label="Done" /> : i + 1}</span>
                    {label}
                  </NavLink>
                ) : (
                  <span className="step-locked" title={`Finish "${steps[i - 1].label}" first`}>
                    <span className="step-mark">
                      <Lock aria-label="Locked" />
                    </span>
                    {label}
                  </span>
                )}
              </li>
            ))}
          </ol>
        </nav>
        <NavLink to="/account" className="account">
          <CircleUser aria-hidden="true" />
          <span>{user.name.split(' ')[0]}</span>
        </NavLink>
      </header>
      <main className="page">
        <ErrorNote onRetry={reload}>{error}</ErrorNote>
        {ready ? <Outlet /> : !error && <Loading />}
      </main>
    </ProgressContext>
  )
}

export function PageHead({ title, children, action }) {
  return (
    <header className="page-head">
      <div>
        <h1>{title}</h1>
        {children && <p>{children}</p>}
      </div>
      {action}
    </header>
  )
}
