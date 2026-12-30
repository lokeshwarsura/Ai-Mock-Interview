import { beforeEach, expect, it, vi } from 'vitest'
import { clearDrafts, draftsFor } from './drafts'

beforeEach(() => {
  const data = new Map()
  vi.stubGlobal('localStorage', {
    getItem: (k) => data.get(k) ?? null, setItem: (k, v) => data.set(k, v), removeItem: (k) => data.delete(k),
    key: (i) => [...data.keys()][i] ?? null, get length() { return data.size },
  })
})

it('keeps a draft for one person and one question', () => {
  draftsFor('a@x.com').save(1, 'half an answer')
  expect(draftsFor('a@x.com').load(1)).toBe('half an answer')
  expect(draftsFor('a@x.com').load(2)).toBe('')
  expect(draftsFor('b@x.com').load(1)).toBe('')
})
it('forgets an emptied draft, and all drafts on log out, but nothing else', () => {
  localStorage.setItem('interview-practice-token', 't')
  const drafts = draftsFor('a@x.com')
  drafts.save(1, 'x')
  drafts.save(1, ' ')
  expect(drafts.load(1)).toBe('')
  drafts.save(1, 'x')
  drafts.save(2, 'y')
  clearDrafts()
  expect(drafts.load(1) + drafts.load(2)).toBe('')
  expect(localStorage.getItem('interview-practice-token')).toBe('t')
})
it('works without storage', () => {
  vi.stubGlobal('localStorage', { getItem() { throw new Error('blocked') }, setItem() { throw new Error('full') } })
  const drafts = draftsFor('a@x.com')
  drafts.save(1, 'x')
  expect(drafts.load(1)).toBe('')
  clearDrafts()
})
