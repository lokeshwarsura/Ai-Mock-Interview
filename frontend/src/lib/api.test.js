import { beforeEach, expect, it, vi } from 'vitest'
import { api, setSignedOutHandler } from './api'

let stored, signedOut
beforeEach(() => {
  stored = 'token'
  signedOut = 0
  setSignedOutHandler(() => (signedOut += 1))
  vi.stubGlobal('localStorage', { getItem: () => stored, setItem: (_, v) => (stored = v), removeItem: () => (stored = null) })
  vi.stubGlobal('fetch', async () => ({ ok: false, status: 401, json: async () => ({ detail: 'No.' }) }))
})

it('signs out when the session has ended', async () => {
  await expect(api('/interviews/1')).rejects.toThrow('No.')
  expect([stored, signedOut]).toEqual([null, 1])
})
it('signs out when another tab already logged out', async () => {
  stored = null
  await expect(api('/interviews/1/answers/2', { method: 'POST', body: {} })).rejects.toThrow('No.')
  expect(signedOut).toBe(1)
})
it('treats a wrong password as a wrong password', async () => {
  stored = null
  await expect(api('/auth/login', { method: 'POST', body: {} })).rejects.toThrow('No.')
  expect(signedOut).toBe(0)
})
