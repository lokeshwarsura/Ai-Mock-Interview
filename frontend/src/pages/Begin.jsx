import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import DeleteInterview from '../components/DeleteInterview'
import { PageHead } from '../components/Shell'
import { ErrorNote } from '../components/Ui'
import { api } from '../lib/api'
import { formatDate } from '../lib/format'
import { useProgress } from '../lib/progress'

const CHOICES = [
  { length: 'short', name: 'Short', time: 'About 10 minutes', parts: ['Introduce yourself', 'One question about your own work', 'Three skill questions, easy to hard'] },
  { length: 'full', name: 'Full', time: 'About 25 minutes', parts: ['Introduce yourself', 'Two questions about your resume', 'Five skill questions, easy to hard', 'One example of how you work'] },
  { length: 'hr', name: 'HR', time: 'About 15 minutes', parts: ['Introduce yourself', 'What drives you, and what you are good at', 'Three examples of how you work', 'One closing question'] },
]

/** Step 3: choose an interview and go. */
export default function Begin() {
  const { interviews, reload } = useProgress()
  const navigate = useNavigate()
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const open = interviews.filter((i) => !i.finished)

  async function start(length) {
    setBusy(true)
    setError('')
    try {
      const { id } = await api('/interviews', { method: 'POST', body: { length } })
      navigate(`/interview/${id}`)
    } catch (e) {
      setError(e.message)
      setBusy(false)
    }
  }

  return (
    <>
      <PageHead title="Start an interview">
        The questions come from your resume and skills, and every interview brings new ones: harder where you did well, easier where you struggled. You get
        a follow-up question when something is missing.
      </PageHead>
      <ErrorNote>{error}</ErrorNote>
      {open.length > 0 && (
        <section className="unfinished">
          <h2>Not finished yet</h2>
          <ul>
            {open.map((i) => (
              <li key={i.id}>
                <p>
                  <strong>{i.title}</strong> {formatDate(i.created_at)}
                </p>
                <Link to={`/interview/${i.id}`} className="button">
                  Continue
                </Link>
                <DeleteInterview id={i.id} onDeleted={reload} />
              </li>
            ))}
          </ul>
        </section>
      )}
      <div className="choices">
        {CHOICES.map(({ length, name, time, parts }) => (
          <section key={length}>
            <h2>{name}</h2>
            <p>{time}</p>
            <ul>
              {parts.map((part) => (
                <li key={part}>{part}</li>
              ))}
            </ul>
            <button type="button" className={length === 'short' ? 'button button-large' : 'button-plain button-large'} disabled={busy} onClick={() => start(length)}>
              Start the {name === 'HR' ? name : name.toLowerCase()} interview
            </button>
          </section>
        ))}
      </div>
    </>
  )
}
