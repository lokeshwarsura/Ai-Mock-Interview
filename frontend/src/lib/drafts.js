const PREFIX = 'interview-practice-draft:'

// Storage can be full or blocked. Losing a draft must never break the interview.
function attempt(action) {
  try {
    return action()
  } catch {
    return null
  }
}

/** Answers not sent yet, kept in this browser so a refresh, a lost login or leaving doesn't lose them. */
export function draftsFor(email) {
  const key = (answerId) => `${PREFIX}${email}:${answerId}`
  return {
    load: (answerId) => attempt(() => localStorage.getItem(key(answerId))) ?? '',
    save(answerId, text) {
      attempt(() => (text.trim() ? localStorage.setItem(key(answerId), text) : localStorage.removeItem(key(answerId))))
    },
    clear: (answerId) => attempt(() => localStorage.removeItem(key(answerId))),
  }
}

/** Forgets every draft, so the next person on this computer can't find them. */
export function clearDrafts() {
  attempt(() => {
    const keys = Array.from({ length: localStorage.length }, (_, i) => localStorage.key(i))
    keys.filter((k) => k.startsWith(PREFIX)).forEach((k) => localStorage.removeItem(k))
  })
}
