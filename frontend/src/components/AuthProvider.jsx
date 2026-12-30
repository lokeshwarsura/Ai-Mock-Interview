import { useCallback, useEffect, useMemo, useState } from 'react'
import { api, setSignedOutHandler, token } from '../lib/api'
import { AuthContext } from '../lib/auth'
import { clearDrafts } from '../lib/drafts'

export default function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [status, setStatus] = useState(() => (token.get() ? 'loading' : 'ready'))
  const [error, setError] = useState('')
  const [expired, setExpired] = useState(false)

  const load = useCallback(
    () =>
      api('/auth/me')
        .then((me) => {
          setUser(me)
          setStatus('ready')
        })
        .catch((e) => {
          setError(e.message)
          setStatus(e.status === 401 ? 'ready' : 'error')
        }),
    [],
  )

  useEffect(() => {
    setSignedOutHandler(() => {
      setExpired(true)
      setUser(null)
    })
    if (token.get()) load()
  }, [load])

  const value = useMemo(
    () => ({
      user,
      status,
      error,
      expired,
      retry() {
        setStatus('loading')
        load()
      },
      async enter(path, body) {
        const result = await api(path, { method: 'POST', body })
        token.set(result.token)
        setExpired(false)
        setUser(result.user)
      },
      async logOut() {
        await api('/auth/logout', { method: 'POST' }).catch(() => {})
        token.clear()
        clearDrafts()
        setExpired(false)
        setUser(null)
      },
      forget() {
        token.clear()
        clearDrafts()
        setUser(null)
      },
    }),
    [user, status, error, expired, load],
  )
  return <AuthContext value={value}>{children}</AuthContext>
}
