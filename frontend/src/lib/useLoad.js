import { useCallback, useEffect, useState } from 'react'
import { api } from './api'

/** Loads one API path. `data` stays null until the first success; `loaded` tells that from a null answer. */
export function useLoad(path) {
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  const [loaded, setLoaded] = useState(false)
  const load = useCallback(
    () =>
      api(path).then(
        (result) => {
          setData(result)
          setLoaded(true)
          setError('')
        },
        (e) => setError(e.message),
      ),
    [path],
  )
  useEffect(() => {
    load()
  }, [load])
  return { data, setData, error, load, loaded }
}
