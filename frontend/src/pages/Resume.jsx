import { FileUp } from 'lucide-react'
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { PageHead } from '../components/Shell'
import { ErrorNote } from '../components/Ui'
import { api } from '../lib/api'
import { useProgress } from '../lib/progress'

export default function Resume() {
  const { resume, setResume } = useProgress()
  const navigate = useNavigate()
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [over, setOver] = useState(false)
  const [pasting, setPasting] = useState(false)

  async function send(path, body) {
    setBusy(true)
    setError('')
    try {
      setResume(await api(path, { method: 'POST', body }))
      navigate('/skills')
    } catch (e) {
      setError(e.message)
      setBusy(false)
    }
  }
  function upload(file) {
    if (!file || busy) return
    const form = new FormData()
    form.append('file', file)
    send('/resumes', form)
  }

  return (
    <div className="narrow">
      <PageHead title={resume ? 'Use a different resume' : 'Start with your resume'}>
        {resume
          ? `You're using ${resume.filename}. A new one replaces it. Your past reports stay.`
          : 'We read it to find your skills, then build your interview around them.'}
      </PageHead>
      <ErrorNote>{error}</ErrorNote>
      <label
        className={`drop${over ? ' drop-over' : ''}${busy ? ' drop-busy' : ''}`}
        onDragOver={(e) => {
          e.preventDefault()
          setOver(true)
        }}
        onDragLeave={() => setOver(false)}
        onDrop={(e) => {
          e.preventDefault()
          setOver(false)
          upload(e.dataTransfer.files[0])
        }}
      >
        <input
          type="file"
          accept=".pdf,.txt"
          disabled={busy}
          onChange={(e) => {
            upload(e.target.files[0])
            e.target.value = ''
          }}
        />
        <FileUp aria-hidden="true" />
        <strong role={busy ? 'status' : undefined}>{busy ? 'Reading your resume' : 'Choose your resume'}</strong>
        <span>{busy ? 'This takes a few seconds.' : 'or drop it here. PDF or .txt, up to 5 MB.'}</span>
      </label>
      {pasting ? (
        <form
          className="form"
          onSubmit={(e) => {
            e.preventDefault()
            send('/resumes/text', { text: new FormData(e.currentTarget).get('text') })
          }}
        >
          <label>
            Resume text
            <textarea name="text" rows={9} required maxLength={60000} />
          </label>
          <button className="button" disabled={busy}>
            Read this text
          </button>
        </form>
      ) : (
        <button type="button" className="link" onClick={() => setPasting(true)}>
          Paste the text instead
        </button>
      )}
      <p className="small">
        We keep the skills we find and up to 12 lines about your work, so that we can ask about them. You see them on the next page and can remove any. We
        don't keep the file or the rest of its text.
      </p>
    </div>
  )
}
