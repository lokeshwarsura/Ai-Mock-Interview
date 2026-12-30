import { createContext, use } from 'react'

/** The person's resume and interviews, loaded once by the signed-in frame. */
export const ProgressContext = createContext(null)
export const useProgress = () => use(ProgressContext)

export function listNames(names) {
  if (names.length < 2) return names.join('')
  return `${names.slice(0, -1).join(', ')} and ${names.at(-1)}`
}
