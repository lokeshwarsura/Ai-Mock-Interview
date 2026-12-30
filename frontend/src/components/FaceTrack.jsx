import { EMOTIONS } from '../lib/faceMood'

const momentsOf = (a) => [...a.track, ...(a.follow_up?.track ?? [])].filter((m) => m.emotions)
const percent = (v) => `${Math.round(v * 100)}%`
const clearest = (shares) => EMOTIONS[shares.indexOf(Math.max(...shares))]

/** Every expression at every moment. The darker a square, the clearer that expression was. */
export default function FaceTrack({ answers, note }) {
  const seen = answers.map((a, i) => ({ id: a.id, number: i + 1, category: a.category, moments: momentsOf(a) })).filter((a) => a.moments.length)
  if (!seen.length) return null
  const changed = note?.change && seen.find((a) => a.id === note.change.answer_id)
  return (
    <section>
      <h2>Your facial expressions, start to finish</h2>
      {note && (
        <p className="face-note">
          You mostly looked {note.main}.
          {changed && ` On question ${changed.number}, ${changed.category}, you looked ${note.change.emotion} more than elsewhere: ${percent(note.change.here)} against ${percent(note.change.elsewhere)}.`}
        </p>
      )}
      <div className="track-scroll">
        <div className="faces" style={{ '--answers': seen.length }}>
          <div className="faces-names" aria-hidden="true">
            {EMOTIONS.map((name) => (
              <span key={name}>{name}</span>
            ))}
          </div>
          {seen.map((a) => (
            <div key={a.id}>
              <p className="track-head">
                <b>{a.number}</b> {a.category}
              </p>
              <div className="faces-grid" role="img" aria-label={`${a.category}: ${a.moments.map((m) => clearest(m.emotions).toLowerCase()).filter((name, i, all) => name !== all[i - 1]).join(', then ')}`}>
                {a.moments.map((m, column) => (
                  <div key={column}>
                    {m.emotions.map((share, i) => (
                      <i key={i} style={{ '--share': share }} title={`${EMOTIONS[i]} ${percent(share)}`} />
                    ))}
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>
      </div>
      <p className="faces-key small">
        Not seen <i style={{ '--share': 0 }} />
        <i style={{ '--share': 0.33 }} />
        <i style={{ '--share': 0.66 }} />
        <i style={{ '--share': 1 }} /> Very clear. Each column is about 3 seconds.
      </p>
    </section>
  )
}
