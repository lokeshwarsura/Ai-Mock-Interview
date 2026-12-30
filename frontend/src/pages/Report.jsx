import { ArrowDownToLine, Check, CircleAlert, Info, Minus, X } from 'lucide-react'
import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import DeleteInterview from '../components/DeleteInterview'
import FaceTrack from '../components/FaceTrack'
import { PageHead } from '../components/Shell'
import { MoodKey, MoodSplit, SessionTrack, Shares } from '../components/Track'
import { Bar, ErrorNote, Loading } from '../components/Ui'
import { api } from '../lib/api'
import { formatDate, plural } from '../lib/format'
import { partsTold, STORY } from '../lib/parts'
import { listNames, useProgress } from '../lib/progress'
import { useLoad } from '../lib/useLoad'

const COVER = { covered: [Check, 'Covered'], partly: [Minus, 'Partly covered'], missed: [X, 'Not mentioned'] }
const FACES = { neutral: 'Neutral', happy: 'Happy', surprised: 'Surprised', sad: 'Sad', angry: 'Angry', disgusted: 'Disgusted', afraid: 'Afraid' }
const EYES = { contact: 'On the screen', down: 'Looking down', away: 'Looking away' }
const SENTIMENT = { positive: 'Positive', neutral: 'Neutral', negative: 'Negative' }
const FEELINGS = { proud: 'Proud', happy: 'Happy', hopeful: 'Hopeful', neutral: 'Matter-of-fact', unsure: 'Unsure', nervous: 'Nervous', frustrated: 'Frustrated', disappointed: 'Disappointed' }
const tone = (score) => (score >= 70 ? 'bar-good' : score >= 40 ? 'bar-mid' : 'bar-weak')

function headline(r) {
  if (r.content !== null) return r.content >= 80 ? 'Your answers were complete.' : r.content >= 50 ? 'Good answers. Add the parts that were missing.' : 'Your answers need reasons and real examples.'
  const strong = r.skills.filter((s) => s.score >= 70).map((s) => s.name)
  const weak = r.skills.filter((s) => s.score < 40).map((s) => s.name)
  if (strong.length && weak.length) return `Strong on ${listNames(strong)}. ${listNames(weak)} ${weak.length > 1 ? 'need' : 'needs'} work.`
  if (strong.length) return `Strong on ${listNames(strong)}.`
  if (weak.length) return `${listNames(weak)} ${weak.length > 1 ? 'need' : 'needs'} work.`
  return r.skills.length ? 'You know the basics. Add more detail to each answer.' : 'Your answers are saved.'
}

/** How much a soft skill moved since the interview before this one, when that is more than chance. */
const Change = ({ step }) => (step ? <small className={step > 0 ? 'up' : 'down'}>{`${step > 0 ? 'Up' : 'Down'} ${Math.abs(step)} since last time`}</small> : null)

/** How much speech the soft skills rest on. */
function Basis({ basis, dated }) {
  const said = basis && `${plural(basis.words, 'word')} in ${basis.seconds < 100 ? plural(basis.seconds, 'second') : plural(Math.round(basis.seconds / 60), 'minute')}`
  return (
    <>
      {dated && (
        <p className="note note-plain">
          <Info aria-hidden="true" /> This interview is from before the voice, eye and body readings were corrected, so they are left out.
        </p>
      )}
      {basis && !basis.enough && (
        <p className="note note-warn">
          <CircleAlert aria-hidden="true" /> You spoke only {said}. That is too little for a fair picture, so treat these scores as rough. Aim for half a minute
          or more in each answer.
        </p>
      )}
      {basis?.enough && <p className="small">Based on {said} of speech.</p>}
    </>
  )
}

function CameAcross({ a }) {
  const c = a.came_across
  const facts = [
    c.confidence !== null && ['Confidence', c.confidence],
    c.contact !== null && ['Eyes on the screen', `${Math.round(c.contact * 100)}%`],
    c.expression && ['Mostly', FACES[c.expression].toLowerCase()],
    c.pace && ['Words a minute', c.pace],
  ].filter(Boolean)
  if (!facts.length) return null
  return (
    <dl className="came">
      {facts.map(([name, value]) => (
        <div key={name}>
          <dt>{name}</dt>
          <dd>{value}</dd>
        </div>
      ))}
    </dl>
  )
}

function Mark({ kind, children }) {
  const [Icon, label] = COVER[kind]
  return (
    <li className={`mark mark-${kind}`}>
      <Icon aria-hidden="true" />
      <span>
        <span className="sr-only">{label}: </span>
        {children}
      </span>
    </li>
  )
}

/** The pauses and fillers of one spoken answer, as a sentence. */
function heard({ delivery, fillers }) {
  const found = [
    delivery && delivery.pauses !== null && (delivery.pauses ? plural(delivery.pauses, 'long pause') : 'no long pauses'),
    delivery && fillers !== null && (fillers ? `about ${plural(fillers, 'filler')} such as "um"` : 'hardly any fillers'),
  ]
  const text = found.filter(Boolean).join(' and ')
  return text && `${text[0].toUpperCase()}${text.slice(1)}.`
}

function Answer({ a, number }) {
  return (
    <article id={`answer-${a.id}`} className="answer">
      <header>
        <p>
          Question {number}, {a.category}
        </p>
        <h3>{a.question}</h3>
      </header>
      <div className="answer-said">
        {!a.reached ? <p className="muted">You didn't get to this question.</p> : a.transcript ? <blockquote>{a.transcript}</blockquote> : <p className="muted">You skipped this question.</p>}
        {a.follow_up && (
          <>
            <h4>Follow-up: {a.follow_up.question}</h4>
            {a.follow_up.transcript ? <blockquote>{a.follow_up.transcript}</blockquote> : <p className="muted">You skipped this.</p>}
          </>
        )}
        <CameAcross a={a} />
        {heard(a) && <p className="small">{heard(a)}</p>}
        {a.missed_words && <p className="small">Your browser seems to have missed part of what you said here.</p>}
      </div>
      <div className="answer-check">
        {a.score !== null && <Bar score={a.score} tone={tone(a.score)} />}
        {a.contradicts && (
          <p className="note note-warn">
            <CircleAlert aria-hidden="true" /> Part of this seems to say the opposite of the points below. Check which way round it goes.
          </p>
        )}
        {a.points && (
          <>
            <h4>{a.kind === 'motivation' ? 'What an interviewer listens for' : 'What a good answer covers'}</h4>
            <ul>
              {a.points.map((p) => (
                <Mark key={p.text} kind={p.cover}>
                  {p.text}
                </Mark>
              ))}
            </ul>
          </>
        )}
        {a.story && a.kind !== 'introduction' && a.transcript && (
          <>
            <h4>What a good example includes</h4>
            <ul>
              {STORY.map(([key, label]) => (
                <Mark key={key} kind={a.story[key] ? 'covered' : 'missed'}>
                  {label}
                </Mark>
              ))}
            </ul>
          </>
        )}
      </div>
    </article>
  )
}

export default function Report() {
  const { id } = useParams()
  const navigate = useNavigate()
  const { reload } = useProgress()
  const { data: r, error, load } = useLoad(`/interviews/${id}/report`)
  const [startError, setStartError] = useState('')

  if (error) return <ErrorNote onRetry={load}>{error}</ErrorNote>
  if (!r) return <Loading />
  const soft = r.soft_skills
  const named = Object.fromEntries(soft.skills.map((s) => [s.key, s]))
  const improve = named[soft.improve]
  const weakest = r.skills.at(-1)
  const about = r.answers.map(partsTold).filter(Boolean)

  async function practise(skill) {
    setStartError('')
    try {
      const { id: next } = await api('/interviews', { method: 'POST', body: { skill } })
      navigate(`/interview/${next}`)
    } catch (e) {
      setStartError(e.message)
    }
  }

  return (
    <div className="report">
      <PageHead
        title={headline(r)}
        action={
          <button type="button" className="button-plain no-print" onClick={() => window.print()}>
            <ArrowDownToLine aria-hidden="true" /> Save as PDF
          </button>
        }
      >
        Interview on {r.title}, {formatDate(r.created_at)}
      </PageHead>
      <ErrorNote>{startError}</ErrorNote>
      {r.suspended && (
        <p className="note note-warn">
          <CircleAlert aria-hidden="true" /> This interview was suspended because the camera stopped too often. Only the questions you reached are scored.
        </p>
      )}

      <section className="scores" aria-label="Scores">
        <div className="score-main">
          <strong>{r.overall ?? '–'}</strong>
          <span>{r.overall === null ? 'Nothing could be scored' : 'overall, out of 100'}</span>
        </div>
        {r.content === null ? (
          <div>
            <h2>Knowledge</h2>
            <Bar score={r.knowledge} />
            <p>How close your answers were in meaning to good ones, and how many key points they covered. {r.soft !== null && 'Counts for 70%.'}</p>
          </div>
        ) : (
          <div>
            <h2>What you said</h2>
            <Bar score={r.content} />
            <p>How much of what an interviewer listens for was in your answers: a reason, an example, what you did and what came of it. {r.soft !== null && 'Counts for half.'}</p>
          </div>
        )}
        <div>
          <h2>Soft skills</h2>
          <Bar score={r.soft} />
          <p>How you came across: your confidence, voice, expression, eye contact, fluency and the way you told your examples. {r.knowledge !== null ? 'Counts for 30%.' : r.content !== null && 'Counts for half.'}</p>
        </div>
      </section>

      <section className="timeline">
        <h2>Your interview, start to finish</h2>
        <SessionTrack answers={r.answers} onPick={(answer) => document.getElementById(`answer-${answer}`)?.scrollIntoView({ behavior: 'smooth' })} />
        <MoodKey answers={r.answers} />
        {soft.tensest && <p>You came across as most tense on {soft.tensest}.</p>}
      </section>

      <div className="two">
        <section>
          <h2>{r.content === null ? 'Skill by skill' : 'Question by question'}</h2>
          {r.skills.length + about.length === 0 && <p className="muted">No questions were answered.</p>}
          <ul className="ranking">
            {r.content !== null &&
              about.map((q) => (
                <li key={q.id}>
                  <strong>{q.name}</strong>
                  <Bar score={Math.round((100 * q.told) / q.all)} tone={tone((100 * q.told) / q.all)} />
                  <small>
                    {q.told} of {q.all} parts
                  </small>
                </li>
              ))}
            {r.skills.map((s) => (
              <li key={s.name}>
                <strong>{s.name}</strong>
                <Bar score={s.score} tone={tone(s.score)} />
                <small>{s.level}</small>
              </li>
            ))}
          </ul>
          {weakest && weakest.score < 70 && (
            <button type="button" className="button no-print" onClick={() => practise(weakest.name)}>
              Practise {weakest.name}
            </button>
          )}
        </section>
        <section>
          <h2>Soft skills</h2>
          <Basis basis={soft.basis} dated={soft.dated} />
          <ul className="ranking ranking-notes">
            {soft.skills.map((s) => (
              <li key={s.key}>
                <strong>{s.name}</strong>
                <Bar score={s.score} />
                {s.note && (
                  <p>
                    {s.note} <Change step={r.changes[s.key]} />
                  </p>
                )}
              </li>
            ))}
          </ul>
        </section>
      </div>

      {(soft.strengths.length > 0 || improve) && (
        <section className="advice">
          {soft.strengths.length > 0 && (
            <div>
              <h2>Your strengths</h2>
              <p>{listNames(soft.strengths.map((k, i) => (i ? named[k].name.toLowerCase() : named[k].name)))}. Keep doing what you're doing.</p>
            </div>
          )}
          {improve && (
            <div>
              <h2>Work on {improve.name.toLowerCase()}</h2>
              <p>{improve.tip}</p>
            </div>
          )}
        </section>
      )}

      <section className="across">
        <h2>How you came across</h2>
        <div className="sure">
          <div>
            <h3>Confidence</h3>
            <strong>{r.confidence?.score ?? '–'}</strong>
            <p>{r.confidence ? (r.confidence.hedges ? `You used ${plural(r.confidence.hedges, 'doubtful phrase')}, such as "maybe" or "I guess".` : 'You used no doubtful phrases, such as "maybe" or "I guess".') : 'Speak your answers to have this measured.'}</p>
          </div>
          {r.confidence && (
            <ul className="ranking">
              {r.confidence.parts.map((p) => (
                <li key={p.name}>
                  <strong>{p.name}</strong>
                  <Bar score={p.score} tone={tone(p.score)} />
                </li>
              ))}
            </ul>
          )}
        </div>
        <div className="moods">
          <MoodSplit name="Voice" shares={r.feelings.voice} />
          <MoodSplit name="Face" shares={r.feelings.face} />
        </div>
        <div className="share-grid">
          <Shares name="Facial expressions" shares={r.expressions} names={FACES} />
          <Shares name="Where you looked" shares={r.eyes} names={EYES} />
          <Shares name="Sentiment of your words" shares={r.words?.sentiment} names={SENTIMENT} />
          <Shares name="Emotions in your words" shares={r.words?.emotions} names={FEELINGS} />
        </div>
        <p className="small">Your words are read this way only where you talk about yourself, not in answers about a tool.</p>
      </section>

      <FaceTrack answers={r.answers} note={r.face} />

      <section>
        <h2>Your answers</h2>
        {r.answers.map((a, i) => (
          <Answer key={a.id} a={a} number={i + 1} />
        ))}
      </section>

      <footer className="report-foot">
        <p className="small">
          These scores are for practice, not for choosing who to hire. They are estimates of how you came across, not of what you felt. We tested them on
          people and texts the models had never met. Viewers had rated 150 people who talked to a webcam, and those ratings rise with our soft-skill score,
          though only loosely. Looks at the screen were recognised 96% of the time, and most looks well away from it were noticed. People who simply talked
          were read as neutral in 86% of the looks and heard as calm in 94% of what they said. Most smiles were seen, but the other expressions that actors
          showed were named right about half the time or less. Moods that actors put in their voice were heard right 71% of the time, but only 52% on recordings
          made elsewhere, so treat both as a hint. About 7 in 10 "um"s are heard. The sentiment of the words was right 69% of the time.
        </p>
        <div className="actions no-print">
          <Link to="/interview" className="button">
            Do another interview
          </Link>
          <Link to="/reports">All reports</Link>
          <DeleteInterview
            id={r.id}
            onDeleted={async () => {
              await reload()
              navigate('/reports')
            }}
          />
        </div>
      </footer>
    </div>
  )
}
