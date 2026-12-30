import { lazy, Suspense, useLayoutEffect } from 'react'
import { Navigate, Outlet, Route, Routes, useLocation } from 'react-router-dom'
import Shell from './components/Shell'
import { ErrorNote, Loading } from './components/Ui'
import { useAuth } from './lib/auth'
import { useProgress } from './lib/progress'
import Account from './pages/Account'
import AuthPage from './pages/AuthPage'
import Begin from './pages/Begin'
import Report from './pages/Report'
import Reports from './pages/Reports'
import Resume from './pages/Resume'
import Skills from './pages/Skills'
import Welcome from './pages/Welcome'

const Interview = lazy(() => import('./pages/Interview')) // Brings the camera and voice models with it.
const Waiting = ({ children }) => <main className="waiting">{children}</main>

function Private() {
  const { user, status, error, retry } = useAuth()
  const location = useLocation()
  if (status === 'loading') return <Waiting><Loading /></Waiting>
  if (status === 'error') return <Waiting><ErrorNote onRetry={retry}>{error}</ErrorNote></Waiting>
  return user ? <Outlet /> : <Navigate to="/login" replace state={{ from: location.pathname }} />
}

function Public() {
  const { user, status } = useAuth()
  const location = useLocation()
  if (status === 'loading') return <Waiting><Loading /></Waiting>
  return user ? <Navigate to={location.state?.from || '/skills'} replace /> : <Outlet />
}

/** Sends people back to the first step they haven't done. */
function Step({ needs }) {
  const { resume, interviews } = useProgress()
  if (!resume) return <Navigate to="/resume" replace />
  if (needs !== 'resume' && !resume.confirmed) return <Navigate to="/skills" replace />
  if (needs === 'report' && !interviews.some((i) => i.finished)) return <Navigate to="/interview" replace />
  return <Outlet />
}

export default function App() {
  const { pathname } = useLocation()
  useLayoutEffect(() => {
    window.scrollTo(0, 0) // Not returned: it gives a promise in new browsers, which React would call.
  }, [pathname])
  return (
    <Routes>
      <Route element={<Public />}>
        <Route path="/" element={<Welcome />} />
        <Route path="/login" element={<AuthPage key="login" mode="login" />} />
        <Route path="/signup" element={<AuthPage key="signup" mode="signup" />} />
      </Route>
      <Route element={<Private />}>
        <Route element={<Shell />}>
          <Route path="/resume" element={<Resume />} />
          <Route element={<Step needs="resume" />}>
            <Route path="/skills" element={<Skills />} />
          </Route>
          <Route element={<Step needs="skills" />}>
            <Route path="/interview" element={<Begin />} />
          </Route>
          <Route element={<Step needs="report" />}>
            <Route path="/reports" element={<Reports />} />
          </Route>
          <Route path="/report/:id" element={<Report />} />
          <Route path="/account" element={<Account />} />
        </Route>
        <Route path="/interview/:id" element={<Suspense fallback={<Waiting><Loading /></Waiting>}><Interview /></Suspense>} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}
