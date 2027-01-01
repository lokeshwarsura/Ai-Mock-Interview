# AI Mock Interview

![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react)
![Vite 8](https://img.shields.io/badge/Vite-8-646CFF?logo=vite&logoColor=white)
![FastAPI 0.170](https://img.shields.io/badge/FastAPI-0.170-009688?logo=fastapi&logoColor=white)
![SQLite or PostgreSQL](https://img.shields.io/badge/Database-SQLite%20%7C%20PostgreSQL-4169E1?logo=postgresql&logoColor=white)
![ONNX Runtime 1.32](https://img.shields.io/badge/ONNX%20Runtime-1.32-005CED?logo=onnx&logoColor=white)
![MediaPipe 1.5](https://img.shields.io/badge/MediaPipe-1.5-0097A7?logo=mediapipe&logoColor=white)

**A resume-based interview practice app** built with React, FastAPI and small open models that run on your own server and in your browser.

Add your resume, check the skills it shows, then answer questions about your own work, spoken or typed. The report shows what you know, how you came across and what to practise next. It is a practice tool, not a way to judge or hire people. No paid services, no API keys.

> **No invented scores:** anything that wasn't measured is shown as "Not measured" and left out of the averages.

**[Try the live demo](https://ai-interview-gamma-fawn.vercel.app)**

![Interview report with an overall score, a timeline of every answer and soft skills marked as not measured](docs/images/report.png)

<details>
<summary>More screens: home, skills and interview types</summary>

**Home**

![Home page with an example question being answered](docs/images/welcome.png)

**Skills read from a resume**

![Skills page showing the resume line behind each skill and its score](docs/images/skills.png)

**Choosing an interview**

![Short, full and HR interview options](docs/images/choose-interview.png)

</details>

*Screenshots use a made-up resume and typed sample answers, several copied from the expected key points, so the scores are higher than usual. No voice or camera was used.*

---

## Contents

- [Project overview](#project-overview)
- [Capabilities](#capabilities)
- [Architecture](#architecture)
- [Repository layout](#repository-layout)
- [Installation](#installation)
- [Run the application](#run-the-application)
- [Scoring and accuracy](#scoring-and-accuracy)
- [Testing](#testing)
- [Configuration](#configuration)
- [Data and privacy](#data-and-privacy)
- [Troubleshooting](#troubleshooting)
- [Limitations and responsible use](#limitations-and-responsible-use)

---

## Project overview

Reading lists of interview questions doesn't show whether you can explain your own resume aloud. This app asks about the skills and projects you listed, then scores what you said and how you said it.

### Core workflow

1. Add a resume as a file or pasted text.
2. Check the skills and work lines read from it.
3. Choose an interview.
4. Answer by voice or typing, with hints and explanations on request.
5. Get a follow-up when part of an answer is missing.
6. Read the report, then practise the weakest skill.

### Main technologies

| Layer | Technology |
|---|---|
| User interface | React 19, Vite 8, React Router 7 |
| API | FastAPI, SQLAlchemy |
| Database | SQLite locally, Postgres when hosted |
| Models on the server | all-MiniLM-L6-v2, DeBERTa NLI, ONNX Runtime |
| Models in the browser | MediaPipe, ONNX Runtime Web |
| Hosting | Vercel (frontend), Render (backend) |

---

## Capabilities

- **Questions from your resume:** up to 12 lines about your work and projects, which you can remove.
- **420 skill questions** across 70 skills, at three difficulty levels that follow your earlier scores.
- **Four interview types**, including practice for a single skill.
- **Delivery feedback:** voice, face, eye contact, body language, pace and filler words, shown only in the report.
- **Reports** you can save as PDF.

| Interview | Length | What is asked |
|---|---|---|
| Short | ~10 min | Introduction, one resume line, three skill questions |
| Full | ~25 min | Introduction, two resume questions, five skill questions, one work example |
| HR | ~15 min | Introduction, motivation, strengths, three work examples, closing question |
| One skill | n/a | Three questions about that skill |

---

## Architecture

### High-level view

```mermaid
flowchart TD
    U[Candidate] --> UI[React app]
    CAM[Camera and microphone] --> BM[Models in the browser]
    BM -->|readings only| UI
    UI -->|answers and readings| API[FastAPI]
    API --> DB[(SQLite or Postgres)]
    API --> SM[Similarity and contradiction models]
```

### Component responsibilities

| Component | Responsibility |
|---|---|
| `backend/app/resume_parser.py` | Finds skills and the line that shows each |
| `backend/app/questions.py` | Puts an interview together without repeats |
| `backend/app/matching.py` | Scores skill answers |
| `backend/app/listening.py` | Reads answers about yourself for situation, action, result and reason |
| `backend/app/feedback.py` | Builds scores, soft skills and advice |
| `backend/app/interviewer.py` | Follow-ups, hints and explanations |
| `frontend/src/lib/conversation.js` | Steps of the interview in the browser |
| `frontend/src/lib/gaze.js`, `body.js` | Eye contact, posture and hands |
| `frontend/src/lib/faceMood.js`, `voiceTone.js` | Face and voice readings |

### Answer scoring workflow

```mermaid
flowchart LR
    A[Your answer] --> B[Compare with each key point]
    B --> C[Check for contradictions]
    C --> D[Check mixed-up comparisons]
    D --> E[Knowledge score]
```

Key points stay on the server until the interview is finished.

---

## Repository layout

```text
.
├── backend/
│   ├── app/        # API, resume parsing, question planning, scoring
│   ├── data/       # Question banks, one question per line
│   ├── models/     # Server-side models
│   └── tests/
├── frontend/
│   ├── src/        # Pages, interview flow, in-browser analysis
│   └── public/     # Face and voice models
├── tools/          # Training and measurement scripts
└── docs/           # Accuracy results and design notes
```

---

## Installation

### Prerequisites

- [uv](https://docs.astral.sh/uv/)
- Node 22
- Git
- Chrome or Edge to answer by voice. Other browsers can type.

### Clone and install

```bash
git clone https://github.com/lokeshwarsura/Ai-Mock-Interview.git
cd Ai-Mock-Interview

uv venv --python 3.12
uv pip install -r backend/requirements-dev.txt

cd frontend
npm ci
```

---

## Run the application

| Part | Command | Address |
|---|---|---|
| Backend, from the repository root | `uv run --no-project python run_backend.py` | http://localhost:8001 |
| Frontend, from `frontend/` | `npm run dev` | http://localhost:5173 |

### First-run demonstration

1. Create an account.
2. Paste the text of `sample_resume.txt`.
3. Check the skills and choose the short interview.
4. Allow the camera, then answer by voice or typing.
5. Open the report.

### Optional: generated follow-up questions

```bash
uv run --no-project python tools/get_voice_agent.py
```

Windows only as written. It downloads a 1.2 GB language model that runs locally and uses about 2 GB of memory. Without it, follow-ups come from a fixed list. Restart the backend afterwards.

---

## Scoring and accuracy

| Part | Skill interview | HR interview |
|---|---|---|
| Knowledge: how well the answer matches the key points of a good one | 70% | not used |
| What you said: reason, example, your own part, the result | not used | 50% |
| Soft skills: confidence, composure, energy, fluency, eye contact, body language, structure | 30% | 50% |

### Results

Measured on 2026-12-30. The moods and expressions in these tests were acted, and nothing has been checked yet on interviews recorded with this app.

**Answers**

| What was tested | Data | Result |
|---|---|---|
| Score of a good skill answer, on average | 38 unseen answers written for the test | **79** out of 100 |
| Score of a wrong skill answer, on average | 28 unseen answers written for the test | **21** out of 100 |
| Wrong answers noticed as saying the opposite | The same 28 | 26 of 28 |
| Good answers wrongly accused of it | The same 38 | 2 of 38 |
| Mixed-up comparisons noticed | 18 new questions | 15 of 18 (16 after a last adjustment) |
| Action, result, reason or example recognised in answers about yourself | Answers not used to write the rules | about 96% |

**Delivery**

| What was tested | Data | Result |
|---|---|---|
| Soft-skill score against viewers' wish to invite the person | 150 rated webcam clips | 0.26 correlation (about 0.3 is the practical ceiling) |
| Looking at the screen recognised | Photos of 15 people | 96% |
| Face: six expressions | Actors in videos not used for training | 62% (neutral 95%, sad 30%) |
| Voice: acted moods | 91 new people | 71% (guessing gives 25%) |
| Voice: confident or unsure | The same set | 85% |
| "Um"s found | Sound recordings | about 7 in 10 |
| Raised hands found | Photos of people making signs | 92% to 100% |
| Sentiment of words | Written test comments | 69% |

Voice and face results drop on recordings made elsewhere. See [the full results and how they were measured](docs/ACCURACY.md).

---

## Testing

```bash
uv run --no-project python -m pytest backend/tests
cd frontend
npm run lint
npm test
npm run build
```

Passing tests do not prove that a real microphone and camera work well. The repository has no automated CI.

---

## Configuration

| Variable | Default | Purpose |
|---|---|---|
| `DATABASE_URL` | local SQLite file | Use Postgres when hosted |
| `ALLOWED_ORIGINS` | local dev addresses and the live site | Frontend addresses, comma separated |
| `DAILY_INTERVIEW_LIMIT` | `20` | Interviews per user per 24 hours |
| `VOICE_AGENT` | on | `off` stops the language model from starting |
| `VOICE_AGENT_HOME` | `~/.cache/interview-practice` | Where the language model is kept |
| `SESSION_DAYS` | `30` | How long a login lasts |
| `RELOAD` | off | `1` restarts the backend when files change |
| `VITE_API_URL` | set by environment | Backend address, read when the frontend is built |

---

## Data and privacy

- Camera pictures are analysed in your browser and never uploaded. Only the resulting readings are sent.
- Sound recordings and the resume file are not stored. Answers, skills and the lines about your work are.
- Voice answers use the browser's speech-to-text. In Chrome this **sends audio to Google**. Type your answers to avoid it.
- The face, body and hand detectors are downloaded from Google and jsDelivr.

---

## Troubleshooting

| Symptom | Checks |
|---|---|
| "Can't reach the server" | Confirm the backend is running on port 8001. The hosted one can take about a minute to wake |
| Interview won't start | The camera must be allowed and your face in view |
| Voice answers don't appear | Use Chrome or Edge and allow the microphone |
| Follow-ups are always from a list | Fetch the optional language model and restart the backend |
| Question changes don't show | Restart the backend |

---

## Limitations and responsible use

- Scores are for practice. Don't use them to choose who to hire.
- The live backend runs on a free plan: scoring a technical answer can take up to 45 seconds, and accounts are lost on restart unless a Postgres database is set.
- 70 technical skills only. Other fields can use the HR interview.
- A good answer in very different words can be missed.
- Voice and face results describe how someone came across, not what they felt.
- Not yet checked on real interviews recorded with this app.

---

## License

The repository has no license file. Models and data sources are listed in [THIRD_PARTY.md](THIRD_PARTY.md). The eye-tracking weights and soft-skill scales come from **non-commercial** data, so the app can't be used commercially without redoing them.
