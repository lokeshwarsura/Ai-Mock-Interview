# AI Mock Interview

**Practise interviews on your own resume, and see what to work on next.**

[**Try it live →**](https://ai-interview-gamma-fawn.vercel.app)

Add your resume, check the skills it shows, then answer questions about your own work, spoken or typed. The report shows what you know, how you came across, and what to practise. No paid services, no API keys.

> The live backend runs on Render's free plan. A technical answer can take up to 45 seconds to score, and accounts and reports are lost when the server restarts.

## Features

- **Questions from your resume:** up to 12 lines about your work and projects, which you can review and remove.
- **420 skill questions** across 70 skills, at easy, medium and hard levels. Difficulty follows your earlier scores.
- **Four interview types:** short, full, HR, or one skill at a time.
- **Spoken or typed answers,** with follow-ups, hints and explanations.
- **Delivery feedback:** voice, face, eye contact, body language, pace and filler words, shown only in the report.
- **No invented scores:** what isn't measured is shown as "Not measured".

## How it works

```mermaid
flowchart LR
    A[Resume] --> B[Confirm skills] --> C[Interview] --> D[Report]
```

Each step unlocks when the one before it is done.

| Interview | Length | What is asked |
|---|---|---|
| Short | ~10 min | Introduction, one resume line, three skill questions |
| Full | ~25 min | Introduction, two resume questions, five skill questions, one work example |
| HR | ~15 min | Introduction, motivation, strengths, three work examples, closing question |
| One skill | n/a | Three questions about that skill |

## Scoring

| Part | Skill interview | HR interview |
|---|---|---|
| Knowledge: how well the answer matches the key points of a good one | 70% | not used |
| What you said: reason, example, your own part, the result | not used | 50% |
| Soft skills: confidence, composure, energy, fluency, eye contact, body language, structure | 30% | 50% |

In tests on 66 unseen, hand-written skill answers, good answers averaged **79** and wrong ones **21**. Soft-skill scores agree only loosely with human viewers (0.26, where about 0.3 is the practical ceiling). See [how accurate it is](docs/ACCURACY.md).

> Scores are for practice. Don't use them to choose who to hire.

## Privacy

- Camera pictures are analysed in your browser and never uploaded. Only the resulting readings are sent.
- Sound recordings and the resume file are not stored. The lines about your work and your skills are.
- Voice answers use the browser's speech-to-text. In Chrome this **sends audio to Google**. Type your answers to avoid it.
- The face, body and hand detectors are downloaded from Google and jsDelivr.

A camera is required: the interview pauses if it stops or is covered, and the third stop suspends it. A microphone is optional.

## Tech stack

| Layer | Technology |
|---|---|
| Frontend | React 19, Vite 8, React Router 7 |
| Backend | FastAPI, SQLAlchemy, SQLite or Postgres |
| Models on the server | all-MiniLM-L6-v2 (similarity), DeBERTa NLI (contradiction), ONNX Runtime |
| Models in the browser | MediaPipe, ONNX Runtime Web |
| Hosting | Vercel (frontend), Render (backend) |

## Quick start

You need [uv](https://docs.astral.sh/uv/), Node 22 and Git.

```bash
git clone https://github.com/lokeshwarsura/Ai-interview.git
cd Ai-interview
```

**Backend** (http://localhost:8001)

```bash
uv venv --python 3.12
uv pip install -r backend/requirements-dev.txt
uv run --no-project python run_backend.py
```

**Frontend** (http://localhost:5173), in a second terminal:

```bash
cd frontend
npm ci
npm run dev
```

Use Chrome or Edge to answer by voice. Other browsers can type.

### Optional: generated follow-up questions

```bash
uv run --no-project python tools/get_voice_agent.py
```

Windows only as written. Downloads a 1.2 GB language model that runs locally and uses about 2 GB of memory. Without it, follow-ups come from a fixed list. Restart the backend afterwards.

## Configuration

Set these on the server.

| Variable | Default | Purpose |
|---|---|---|
| `DATABASE_URL` | local SQLite file | Use Postgres when hosted |
| `ALLOWED_ORIGINS` | local dev addresses and the live site | Frontend addresses, comma separated |
| `DAILY_INTERVIEW_LIMIT` | `20` | Interviews per user per 24 hours |
| `VOICE_AGENT` | on | `off` stops the language model from starting |
| `VOICE_AGENT_HOME` | `~/.cache/interview-practice` | Where the language model is kept |
| `SESSION_DAYS` | `30` | How long a login lasts |
| `RELOAD` | off | `1` restarts the backend when files change |

The frontend reads `VITE_API_URL` when it is built.

## Tests

```bash
uv run --no-project python -m pytest backend/tests
cd frontend
npm run lint
npm test
npm run build
```

## Project structure

```
backend/app/     API, resume parsing, question planning, scoring
backend/data/    question banks (plain text, one per line)
backend/models/  server-side models
frontend/src/    pages, interview flow, in-browser analysis
tools/           training and measurement scripts
```

Restart the backend after editing the question files.

## Known limitations

- 70 technical skills only. Other fields can use the HR interview.
- A good answer in very different words can be missed.
- Moods and expressions are hints: they were tested on acted recordings.
- No password reset, email verification or database migrations.
- Not yet checked on real interviews recorded with this app.

## Credits and licensing

Models and data sources are listed in [THIRD_PARTY.md](THIRD_PARTY.md). The eye-tracking weights and soft-skill scales come from **non-commercial** data, so this app can't be used commercially without redoing them.
