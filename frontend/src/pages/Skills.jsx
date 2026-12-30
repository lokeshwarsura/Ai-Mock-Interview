import { ArrowRight, Plus, X } from 'lucide-react'
import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { PageHead } from '../components/Shell'
import { Bar, ErrorNote } from '../components/Ui'
import { api } from '../lib/api'
import { plural } from '../lib/format'
import { useProgress } from '../lib/progress'

const levelTone = (level) => ({ Strong: 'bar-good', 'Getting there': 'bar-mid', 'Needs work': 'bar-weak' })[level] ?? ''

function Evidence({ skill }) {
  if (skill.evidence) return <q>{skill.evidence}</q>
  if (skill.used) return 'Mentioned in your work or projects.'
  if (skill.used === false) return 'Only in your skills list. Have an example ready.'
  return skill.found && !skill.added ? 'On your resume.' : 'Added by you.'
}

/** Step 2, first time: the person checks what was read from their resume. */
function CheckSkills({ resume, onDone, onCancel }) {
  const { setResume } = useProgress()
  const all = resume.groups.flatMap((g) => g.skills)
  const [chosen, setChosen] = useState(() => all.filter((s) => s.found).map((s) => s.name))
  const [work, setWork] = useState(resume.work)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const groups = resume.groups
    .map((g) => ({ ...g, skills: g.skills.filter((s) => chosen.includes(s.name)) }))
    .filter((g) => g.skills.length)

  async function save() {
    setBusy(true)
    setError('')
    try {
      setResume(await api('/resumes/skills', { method: 'PUT', body: { skills: chosen, work } }))
      onDone()
    } catch (e) {
      setError(e.message)
      setBusy(false)
    }
  }

  return (
    <>
      <PageHead title={chosen.length ? `We found ${plural(chosen.length, 'skill')}` : 'Which skills do you have?'}>
        {chosen.length
          ? `Your questions come from this list${resume.work.length ? ' and from the lines about your own work' : ''}. Remove anything you would rather not be asked about, and add the skills we missed.`
          : "We didn't recognise any skills we have questions for. Add the ones you know."}
      </PageHead>
      <div className="add-skill">
        <label>
          <Plus aria-hidden="true" />
          <span className="sr-only">Add a skill</span>
          <select value="" onChange={(e) => setChosen([...chosen, e.target.value])}>
            <option value="" disabled>
              Add a skill
            </option>
            {resume.groups.map((g) => (
              <optgroup key={g.name} label={g.name}>
                {g.skills.filter((s) => !chosen.includes(s.name)).map((s) => <option key={s.name}>{s.name}</option>)}
              </optgroup>
            ))}
          </select>
        </label>
      </div>
      {groups.map((g) => (
        <section key={g.name} className="skill-group">
          <h2>{g.name}</h2>
          <ul>
            {g.skills.map((s) => (
              <li key={s.name}>
                <strong>{s.name}</strong>
                <p>
                  <Evidence skill={s} />
                </p>
                <button type="button" className="icon" aria-label={`Remove ${s.name}`} title={`Remove ${s.name}`} onClick={() => setChosen(chosen.filter((n) => n !== s.name))}>
                  <X aria-hidden="true" />
                </button>
              </li>
            ))}
          </ul>
        </section>
      ))}
      {work.length > 0 && (
        <section className="skill-group">
          <h2>Your own work</h2>
          <ul>
            {work.map((line) => (
              <li key={line} className="own-words">
                <p>{line}</p>
                <button type="button" className="icon" aria-label={`Remove: ${line}`} title="Remove this line" onClick={() => setWork(work.filter((l) => l !== line))}>
                  <X aria-hidden="true" />
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}
      <ErrorNote>{error}</ErrorNote>
      <div className="actions actions-end">
        <button type="button" className="button button-large" disabled={busy || !chosen.length} onClick={save}>
          These are my skills
        </button>
        {onCancel && (
          <button type="button" className="button-plain" onClick={onCancel}>
            Cancel
          </button>
        )}
      </div>
    </>
  )
}

export default function Skills() {
  const { resume, interviews } = useProgress()
  const navigate = useNavigate()
  const [editing, setEditing] = useState(false)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  if (!resume.confirmed) return <CheckSkills resume={resume} onDone={() => navigate('/interview')} />
  if (editing) return <CheckSkills resume={resume} onDone={() => setEditing(false)} onCancel={() => setEditing(false)} />

  async function practise(skill) {
    setBusy(true)
    setError('')
    try {
      const { id } = await api('/interviews', { method: 'POST', body: { skill } })
      navigate(`/interview/${id}`)
    } catch (e) {
      setError(e.message)
      setBusy(false)
    }
  }

  const groups = resume.groups.map((g) => ({ ...g, skills: g.skills.filter((s) => s.found) })).filter((g) => g.skills.length)
  const skills = groups.flatMap((g) => g.skills)
  const tried = skills.filter((s) => s.score !== null)
  const weakest = [...tried].sort((a, b) => a.score - b.score)[0]
  const open = interviews.find((i) => !i.finished)

  return (
    <>
      <PageHead
        title="Your skills"
        action={
          <Link to={open ? `/interview/${open.id}` : '/interview'} className="button button-large">
            {open ? 'Continue your interview' : 'Start an interview'} <ArrowRight aria-hidden="true" />
          </Link>
        }
      >
        {tried.length
          ? `${tried.length} of ${plural(skills.length, 'skill')} tested so far.${weakest.score < 70 ? ` ${weakest.name} needs the most practice.` : ''}`
          : `${plural(skills.length, 'skill')} from ${resume.filename}. Each gets a score once you've been asked about it.`}
      </PageHead>
      <ErrorNote>{error}</ErrorNote>
      {groups.map((g) => (
        <section key={g.name} className="skill-group skill-scores">
          <h2>{g.name}</h2>
          <ul>
            {g.skills.map((s) => (
              <li key={s.name}>
                <strong>{s.name}</strong>
                <p>
                  <Evidence skill={s} />
                </p>
                <div>
                  <Bar score={s.score} tone={levelTone(s.level)} label="Not tested yet" />
                  {s.level && <small>{s.level}</small>}
                </div>
                <button type="button" className="button-plain" disabled={busy} onClick={() => practise(s.name)}>
                  Practise<span className="sr-only"> {s.name}</span>
                </button>
              </li>
            ))}
          </ul>
        </section>
      ))}
      <div className="actions actions-end">
        <button type="button" className="link" onClick={() => setEditing(true)}>
          Change this list
        </button>
        <Link to="/resume">Use a different resume</Link>
      </div>
    </>
  )
}
