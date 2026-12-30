import { Link } from 'react-router-dom'
import { MoodKey, SessionTrack } from '../components/Track'
import { Wordmark } from '../components/Ui'

const run = (...parts) => parts.flatMap(([count, voice, face, assured, eyes]) => Array.from({ length: count }, () => ({ voice, face, assured, eyes })))
const EXAMPLE = [
  { id: 1, category: 'Introduction', kind: 'introduction', score: null, words: ['neutral', 'positive'], track: run([3, 'tense', 'calm', 'between', 'down'], [4, 'calm', 'upbeat', 'sure', 'contact']) },
  { id: 2, category: 'Flask project', kind: 'experience', story: { situation: true, action: true, result: true }, score: null, words: ['positive', 'neutral', 'positive'], track: run([5, 'upbeat', 'upbeat', 'sure', 'contact'], [3, 'calm', 'calm', 'sure', 'contact']) },
  { id: 3, category: 'Python', score: 88, track: run([6, 'calm', 'calm', 'sure', 'contact'], [2, 'upbeat', 'calm', 'sure', 'away']) },
  { id: 4, category: 'React', score: 74, track: run([4, 'calm', 'calm', 'between', 'contact'], [3, 'calm', 'upbeat', 'sure', 'contact']) },
  { id: 5, category: 'SQL', score: 31, track: run([2, 'unsure', 'calm', 'between', 'contact'], [5, 'tense', 'tense', 'hesitant', 'away'], [2, 'low', 'calm', 'hesitant', 'down']) },
].map((a) => ({ ...a, reached: true, follow_up: null }))

const STEPS = [
  ['Add your resume', 'A PDF or plain text. We look for your skills and the work that proves them.'],
  ['Check your skills', 'Remove what you would rather not discuss and add anything we missed.'],
  ['Answer the questions', 'One question at a time, spoken or typed. Your own work first, then your skills, from easy to hard. Or practise the HR interview.'],
  ['Read your report', 'What you know, how you came across, and the one skill to practise next.'],
]
const FAQ = [
  ['How are my answers scored?', 'Each answer is compared in meaning with the key points of a good one. You see which points you covered and which you missed. A second check looks for statements that say the opposite.'],
  ['What do my voice and face have to do with it?', 'They count towards your soft skills: how confident, composed, lively and fluent you came across, where you looked and what your hands did. They are estimates of how you looked and sounded, not of what you felt, and they can be wrong.'],
  ['Do you record me?', 'No. Your face, eyes, hands and tone of voice are read in the background, inside your browser, and the pictures and sound are thrown away. You see the result in your report, not while you talk. To turn speech into text, your browser may send the sound to its own provider, such as Google.'],
  ['How does the interview work?', 'You read a question on the screen, then speak or type your answer. Your words appear as you talk. You can ask for a hint or an explanation, or skip a question.'],
  ['Which skills can I be asked about?', '70 technical skills, from Python and SQL to Docker, data structures and machine learning. There is also an HR interview: why you want this work, your strengths, and examples of how you work.'],
  ['Will I get the same questions again?', 'Not soon. There are six questions for each skill, and every interview picks ones you have not had. They get harder where you did well and easier where you struggled.'],
  ['Do I need a camera and a microphone?', 'You need a camera: the interview tracks the emotions on your face. The microphone is up to you, because you can also type your answers. Pictures never leave your browser.'],
]

/** A small version of the interview page. */
function Sample() {
  return (
    <figure className="sample" aria-label="Example of the interview page">
      <div className="sample-main">
        <p className="muted">Question 2 of 5</p>
        <p className="question">Your resume says: "Built a REST API in Python with Flask and MySQL." What was your own part in that, and how did it turn out?</p>
        <div className="answer-box answer-live">
          <p className="answer-status status-listening">
            <span>Listening</span>
            <span>0:24</span>
          </p>
          <p className="answer-heard">I designed the endpoints and the database. The hardest part was the search, because it got slow once we had real data, so I</p>
        </div>
      </div>
    </figure>
  )
}

export default function Welcome() {
  return (
    <div className="site">
      <div className="hero">
        <header className="site-bar">
          <Wordmark />
          <nav aria-label="Account">
            <Link to="/login">Log in</Link>
            <Link to="/signup" className="button">
              Create an account
            </Link>
          </nav>
        </header>
        <div className="hero-body">
          <div className="hero-text">
            <h1>Your resume makes claims. Practise backing them up.</h1>
            <p>Add your resume and answer questions about the skills and projects you listed. Then see what you know and how you came across.</p>
            <Link to="/signup" className="button button-large">
              Start with your resume
            </Link>
          </div>
          <Sample />
        </div>
      </div>

      <main>
        <section className="site-track">
          <h2>See the whole interview at a glance</h2>
          <p>
            In this example, the answers on Python and React were strong. On SQL the score drops, the voice turns tense and hesitant, and the eyes wander.
            That is the skill to practise.
          </p>
          <SessionTrack answers={EXAMPLE} />
          <MoodKey answers={EXAMPLE} />
        </section>

        <section className="site-steps">
          <h2>Four steps, in order</h2>
          <ol>
            {STEPS.map(([title, text], i) => (
              <li key={title}>
                <span aria-hidden="true">{i + 1}</span>
                <h3>{title}</h3>
                <p>{text}</p>
              </li>
            ))}
          </ol>
        </section>

        <section className="site-faq">
          <h2>Good to know</h2>
          <div>
            {FAQ.map(([question, answer]) => (
              <details key={question}>
                <summary>{question}</summary>
                <p>{answer}</p>
              </details>
            ))}
          </div>
        </section>
      </main>
      <footer className="site-foot">
        <Wordmark />
        <p>Answers are scored by AI models. Scores are for practice, not for choosing who to hire.</p>
      </footer>
    </div>
  )
}
