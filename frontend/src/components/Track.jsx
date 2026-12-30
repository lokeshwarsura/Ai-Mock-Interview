import { partsTold } from '../lib/parts'
import { labelOf, STATES } from '../lib/states'

const MOODS = { ...Object.fromEntries(STATES.map((s) => [s.key, s.label])), unsure: 'Unclear' }
const LANES = [
  { key: 'voice', label: 'Voice', names: MOODS },
  { key: 'face', label: 'Face', names: MOODS },
  { key: 'assured', label: 'Sureness', names: { sure: 'Sure', between: 'In between', hesitant: 'Hesitant' } },
  { key: 'eyes', label: 'Eyes', names: { contact: 'On the screen', down: 'Looking down', away: 'Looking away' } },
  { key: 'words', label: 'Words', names: { positive: 'Positive', neutral: 'Neutral', negative: 'Negative' } },
]

function Lane({ points, source, name, names }) {
  const runs = []
  for (const p of points) {
    const state = p[source] ?? 'none'
    if (runs.at(-1)?.state === state) runs.at(-1).count += 1
    else runs.push({ state, count: 1 })
  }
  const heard = runs.filter((r) => r.state !== 'none')
  if (!heard.length) return <div className="lane lane-empty" role="img" aria-label={`${name}: not measured`} />
  return (
    <div className="lane" role="img" aria-label={`${name}: ${heard.map((r) => names[r.state].toLowerCase()).join(', then ')}`}>
      {runs.map((r, i) => (
        <span key={i} className={`mood-${r.state}`} style={{ flexGrow: r.count }} title={r.state === 'none' ? 'Not measured' : names[r.state]} />
      ))}
    </div>
  )
}

/** The whole interview on one line: each answer with its score, and how the voice, face, eyes and words changed during it. */
export function SessionTrack({ answers, onPick }) {
  const reached = answers.filter((a) => a.reached)
  const pointsOf = (a) => ({
    moments: [...a.track, ...(a.follow_up?.track ?? [])],
    words: [...(a.words ?? []), ...(a.follow_up?.words ?? [])].map((words) => ({ words })),
  })
  const all = reached.map(pointsOf)
  // A lane that was never measured says nothing, apart from the main two.
  const lanes = LANES.filter((l) => ['voice', 'face'].includes(l.key) || all.some((p) => p.moments.some((m) => m[l.key]) || (l.key === 'words' && p.words.length)))
  return (
    <div className="track-scroll">
      <div className="track" style={{ '--answers': reached.length, '--lanes': lanes.length }}>
        <div className="track-names">
          <span>Answer</span>
          {lanes.map((l) => <span key={l.key}>{l.label}</span>)}
        </div>
        {reached.map((a, i) => {
          const parts = partsTold(a)
          return (
            <button key={a.id} type="button" onClick={() => onPick?.(a.id)} tabIndex={onPick ? 0 : -1}>
              <span className="track-head">
                <b>{i + 1}</b> {a.category}
              </span>
              <span className={`track-score${a.score === null ? ' track-unscored' : ''}`} style={{ '--share': a.score === null && parts ? parts.told / parts.all : (a.score ?? 0) / 100 }}>
                {a.score ?? (parts ? `${parts.told} of ${parts.all} parts` : 'Not scored')}
              </span>
              {lanes.map((l) => (
                <Lane key={l.key} points={l.key === 'words' ? all[i].words : all[i].moments} source={l.key} names={l.names} name={`${a.category}, ${l.label.toLowerCase()}`} />
              ))}
            </button>
          )
        })}
      </div>
    </div>
  )
}

const KEYS = [
  { name: 'Voice and face', items: [...STATES.map((s) => [s.key, s.label]), ['unsure', 'Unclear']] },
  { name: 'Sureness, eyes, words', items: [['sure', 'Sure, on the screen, positive'], ['between', 'In between'], ['hesitant', 'Hesitant, elsewhere, negative']] },
  { name: 'Any row', items: [['none', 'Not measured']] },
]

export function MoodKey({ answers }) {
  const more = answers.some((a) => a.words || a.track.some((m) => m.assured || m.eyes))
  return (
    <dl className="mood-key">
      {KEYS.filter((k, i) => i !== 1 || more).map((k) => (
        <div key={k.name}>
          <dt>{k.name}</dt>
          {k.items.map(([key, label]) => (
            <dd key={key}>
              <i className={`mood-${key}`} /> {label}
            </dd>
          ))}
        </div>
      ))}
    </dl>
  )
}

export function MoodSplit({ name, shares }) {
  if (!shares) {
    return (
      <div className="split">
        <h3>{name}</h3>
        <p className="bar-none">Not measured</p>
      </div>
    )
  }
  const parts = [...STATES.map((s) => s.key), 'unsure'].filter((k) => shares[k] > 0)
  return (
    <div className="split">
      <h3>{name}</h3>
      <div className="lane" aria-hidden="true">
        {parts.map((k) => <span key={k} className={`mood-${k}`} style={{ flexGrow: shares[k] }} />)}
      </div>
      <p>{parts.map((k) => `${labelOf(k)} ${Math.round(shares[k] * 100)}%`).join(', ')}</p>
    </div>
  )
}

/** One measure split into named shares, the largest first. `names` maps each key to its label. */
export function Shares({ name, shares, names }) {
  const parts = Object.entries(names)
    .map(([key, label]) => ({ key, label, share: shares?.[key] ?? 0 }))
    .filter((p) => p.share >= 0.005)
    .sort((a, b) => b.share - a.share)
  return (
    <div className="shares">
      <h3>{name}</h3>
      {parts.length === 0 && <p className="bar-none">Not measured</p>}
      <ul>
        {parts.map((p) => (
          <li key={p.key}>
            <span>{p.label}</span>
            <i style={{ '--share': p.share }} aria-hidden="true" />
            <b>{Math.round(p.share * 100)}%</b>
          </li>
        ))}
      </ul>
    </div>
  )
}
