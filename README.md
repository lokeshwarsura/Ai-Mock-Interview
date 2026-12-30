# Interview practice

Add your resume, check the skills it shows, then answer questions about your own work, spoken or typed. Your face, eyes, voice and body language are read in the background while you answer. The report shows what you know, how you came across, and what to practise next.

Everything runs on your own server and in the browser. There are no paid services and no keys.

## Run it

You need [uv](https://docs.astral.sh/uv/) and Node 22. Open two terminals in this folder.

**Backend** (http://localhost:8001)

```
uv venv --python 3.12
uv pip install -r backend/requirements-dev.txt
uv run --no-project python run_backend.py
```

**Frontend** (http://localhost:5173)

```
cd frontend
npm ci
npm run dev
```

Use Chrome or Edge to answer by voice. Other browsers can type.

The backend doesn't restart when its files change, because that would cut people off in the middle of an interview. Set `RELOAD=1` while you work on the code.

**Follow-up questions written for each answer (optional, free)**

```
uv run --no-project python tools/get_voice_agent.py
```

This fetches a small language model (1.2 GB) that runs on your computer and uses about 2 GB of memory. Without it, the follow-ups come from a fixed list. Restart the backend afterwards.

## The questions

| Interview | What is asked |
|---|---|
| Short, about 10 minutes | An introduction, one line of your resume, three skill questions |
| Full, about 25 minutes | An introduction, two questions about your resume, five skill questions, one example of how you work |
| HR, about 15 minutes | An introduction, what drives you, your strengths, three examples of how you work, one closing question |
| Practise one skill | Three questions about that skill |

- **Skills:** 420 questions for 70 skills, six for each: two easy, two medium and two hard.
- **Your own work:** up to 12 lines about your work and projects are copied word for word from the resume. You see them on the skills page and can remove any of them. The interview asks about your own part, the hardest problem, a choice you made, or what went wrong.
- **Yourself:** 3 introductions, 26 questions that ask for an example ("Tell me about a time you..."), and 11 about your motivation, strengths and plans.

Every interview picks questions you haven't had yet. In a skill where you averaged 70 or more they get one step harder, and below 40 one step easier. When part of an answer is missing, you get a follow-up, up to three in one interview.

The questions are plain text, one on each line, with a hint and what a good answer covers: `backend/data/skill_questions.txt` and `backend/data/people_questions.txt`. Restart the backend after changing them.

## During the interview

- Questions appear as text, one at a time. Speak and your words appear in the answer box, or type instead. Nothing talks to you.
- **Send and go on** sends the answer. Tick **Send my answer when I stop talking** to let it go on after 3.5 to 7 seconds of silence.
- **Hint** and **Explain** help with a question. You can also ask out loud: "can I have a hint", "what do you mean", "give me a moment", "I wasn't finished", "that's all" or "skip this one". Those words are left out of your answer.
- Your face, eyes, voice and body language are read in the background. Nothing of it is shown until the report.
- The camera is required. The interview starts once your face is in view. If the camera stops, freezes or is covered, the interview pauses and warns you: 2 attempts left, then 1, and the third stop suspends it. Your finished answers are still scored. Pictures never leave the browser. The microphone is optional, because answers can be typed.

## How scoring works

| Part | Share | From |
|---|---|---|
| Knowledge | 70% | Cosine similarity between the answer and each key point of a good one, plus two checks: does the answer support or contradict the key points, and does it mix up the things it compares |
| What you said (HR interview, in place of knowledge) | 50% | Whether you gave what an interviewer listens for: a reason, an example, what you did yourself, what came of it |
| Soft skills | 30%, or 50% in an HR interview | Confidence (flow of speech, wording, voice, eyes), composure (signs of tension in the voice and face, halting speech), energy (smiles, pitch, pace, voice), fluency (pace, long gaps, "um"s heard in the sound), eye contact, body language (hands, posture), structure (situation, action, result) |

What isn't measured is left out, never guessed. Soft skills count only when at least two of them were measured. Speech is judged from 30 words and 12 seconds in the whole interview. Under 150 words, the report says that the scores are rough.

How well it works, as tested on 2026-12-30:

- **Answers about a skill:** on 66 answers that weren't used to set the scoring, the 38 good ones averaged 79 and the 28 wrong ones 21. It noticed 26 of the 28 wrong ones as saying the opposite, and accused 2 of the 38 good ones by mistake. On 18 new questions that compare two things, it noticed 15 of 18 answers with the two mixed up (16 after one last adjustment), and accused none of the right ones. All of these answers were written for the test, not given by candidates.
- **Answers about yourself:** what you did, what came of it, a reason or an example was recognised correctly about 96% of the time, on answers that weren't used to write the rules.
- **Soft skills:** 350 short clips of people talking to a webcam had been rated by viewers (ChaLearn First Impressions). The scales were set on 200 of these people and checked on the other 150. There, a higher soft-skill score went with "I would invite this person to an interview", but only loosely (0.26, where 1 is perfect and 0 is none). About 0.3 is as good as such measurements get. The same person talking the same way twice gets 4 to 10 points more or less.
- **Eyes:** on photos of 15 people at their own laptops (MPIIFaceGaze), judged by weights fitted on the others, looking at the screen was recognised 96% of the time. A look past its edge was noticed 60% of the time when it was 5 to 8 degrees off, about 70% at 8 to 12, and almost always beyond that. The app learns where each person's screen is from a question they start to read and a button they click.
- **Face emotion (FER):** people who only look at their laptop are read as neutral 96% of the time, and people talking to a webcam 86%. On videos of 91 actors it had never seen (CREMA-D), 62% were right over six expressions: neutral 95%, happy 89%, disgusted 72%, angry 53%, afraid 48%, sad 30%. On new photos (FER2013), 66% over seven. On 24 actors recorded elsewhere (RAVDESS), smiles were still found 80% of the time, but sad and angry faces only about 3 times in 10, and surprise almost never.
- **Voice emotion (SER):** ordinary talk was heard as calm 96% of the time in meetings (67 people it had never heard) and 94% in webcam clips. Moods that actors put on were right 71% of the time (91 new people, guessing gives 25%), and confident or unsure 85%. On RAVDESS that fell to 52% and 62%, and low (4%) and unsure (10%) voices were almost always missed: they pass as calm and sure.
- **"Um"s, pauses and pace:** browsers leave "um" out of the text, so a small layer listens for it. It finds about 7 in 10 of them, and a third of those it hears are something else, so over many people the count comes out right to within 5%, with a fan running too. For one person it can be further off. The sound also gives the number of words (96% of the real number over 350 webcam clips), which shows when the browser missed part of an answer.
- **Body language:** hands are found by their own model. In photos of people making signs (HaGRID), it found 92% to 100% of raised hands, and a finger on the lips counted as a hand at the face 96% of the time, a hand at the ear 73%. In 508 pictures of people whose hands never showed, it saw none. Shoulder tilt was right to within about 1.5 degrees on computer-made pictures. Swaying and gestures were never compared with what a person would say.
- **Words:** sentiment right 69% of the time, and one of eight emotions 56%, on the test comments of GoEmotions. Those are written, so expect less on speech.

All moods and expressions above were acted. Nothing has been checked yet on interviews recorded with this app.

Scores are for practice. Don't use them to choose who to hire.

## Settings

Set these as environment variables on the server.

| Name | Default | Purpose |
|---|---|---|
| `DATABASE_URL` | local SQLite file | Use Postgres when hosted, or accounts can be lost on redeploy |
| `ALLOWED_ORIGINS` | `http://localhost:5173` | Your frontend's address; separate several with commas |
| `DAILY_INTERVIEW_LIMIT` | 20 | Interviews per user per 24 hours |
| `VOICE_AGENT` | on | `off` keeps the language model from starting |
| `VOICE_AGENT_HOME` | `.cache/interview-practice` in your home folder | Where the language model is kept |
| `SESSION_DAYS` | 30 | How long a login lasts |
| `RELOAD` | off | `1` restarts the backend when its files change |

The frontend reads `VITE_API_URL` when it is built.

## Tests

```
uv run --no-project python -m pytest backend/tests
cd frontend
npm run lint
npm test
npm run build
```

## Credits

See [THIRD_PARTY.md](THIRD_PARTY.md).
