# Handoff: Interview practice (2026-12-30)

Read this first, then `README.md` (running, scoring, settings). The files in `docs/superpowers` describe earlier versions and are out of date.

## Status
- DONE: rebuilt from scratch after the user rejected the previous look. Strict order: Resume, Skills, Interview, Report. Each step is locked until the one before is done, in the browser and in the API.
- LOOK (fifth version): white pages, dark ink, gold buttons, Archivo type. The interview is a plain page: question, answer box and buttons on the left, the plain camera picture on the right. THE USER REJECTED every version of a 3D interviewer and any talking ("i dont want any maya any model talking just need normal interface"): don't bring back a character, a name or a voice. In the report, the session track (score, voice, face, sureness, eyes and words on one line) is the signature element. Colours are variables at the top of `frontend/src/styles.css`.
- READINGS STAY HIDDEN, at the user's request: no box, dots, emotion or eye reading in the lobby or the interview ("the candidate must not see this but should run in the back ground"). They appear only in the report. What stays visible is the person's own plain picture, camera warnings, and one line in the lobby saying what is read. Keep that line: people should know.
- CAMERA IS REQUIRED, at the user's request: no start without a face in view, and the interview pauses (`loseCamera`, `cameraBack` in `conversation.js`) if it stops, freezes, is muted or is covered for 4 seconds (`pictures.js`). The first stop warns "2 attempts left", the second "1", the third suspends the interview (`suspend` in `conversation.js`, `POST /interviews/{id}/camera-stopped`, table `CameraStop`). The server keeps the count, so a refresh doesn't reset it. It can't tell if a browser never reports a stop.
- LATEST ROUND, after the user said the eye tracking and the soft skills "are not measured properly". They were right. Every measure was checked against real people, and most were wrong for a reason that could be found:
  - Eyes: the old rule recognised looking at one's own screen 56% of the time, because it took every face and laptop to be alike. `gaze.js` now works out the point on the screen in centimetres and learns the person's own offset from places where they surely look (a question that appears, a button they click). Now 96%.
  - Voice: the layers had only heard actors and called ordinary talk low, tense or unsure in half of all moments. They now also learned from ordinary talk.
  - Face: ordinary faces were often called sad or tense. Every look is now compared with the person's usual face (`UsualFace`), and the layer leans less towards sad.
  - Microphone: the browser's own sound cleaning made soft or noisy speech look like silence, which spoiled pauses, pace and the voice check. It is off now (`SOUND` in `devices.js`).
  - "Um"s: browsers leave them out of the text, so every report said "0 filler words". A small layer counts them in the sound.
  - Hands: MediaPipe's body model misses most of them, so they have their own model.
  - Scales: the scores had almost nothing to do with how people came across to viewers (0.06 on 150 rated people). The new ones do, loosely (0.26, where about 0.3 is the most these measurements can give). `tools/ratings` repeats this check. Fewer than 150 words are marked as rough, and under 30 words nothing about speech is scored.
  - Interviews from before can't be repaired. Their voice, eye and body readings show as "Not measured", with the reason (`METHOD` in `recorder.js` and `feedback.py`).
- THE ROUND BEFORE: 420 questions for 70 skills, each with its own hint; 40 questions about the person; an HR interview; questions about their own resume lines from four sides; no repeats, and harder or easier by earlier scores. Scoring goes point by point and notices mixed-up comparisons. What someone says about themselves is read by word rules (`listening.py`). The models are loaded when the interview page opens. The backend doesn't restart when a file changes (`RELOAD=1` turns that on), so restart it by hand.
- SAVED TO GITHUB `main` (public) on 2026-12-31. Pushing to `main` deploys both: Vercel builds the frontend, Render the backend.
- HOSTED: site https://ai-interview-gamma-fawn.vercel.app, backend https://ai-interview-ldm8.onrender.com (Render free plan, 512 MB, starts from the `backend` folder). On Linux the models need far more memory than on Windows: the first deploy was killed for it. With `RENDER` set, `matching.py` loads and feeds them sparingly (peak about 375 MB in Docker with `--memory=512m`; check there, not on Windows). A technical answer can take 45 s. Render's disk is wiped on each restart, so accounts and reports are lost until `DATABASE_URL` points to a Postgres database.
- COST: the user wants no extra expenses. Nothing here is paid. Claude scoring was removed; don't add paid services without asking.
- NOT TESTED: a real person's own microphone and camera with this version. Chrome was tested with recordings of real people as microphone and camera, and with speech-to-text simulated.

## How it works

| Part | File |
|---|---|
| Skills in a resume, and the line that proves each | `backend/app/resume_parser.py` |
| Questions (written for this app), and how an interview is put together | `backend/data/skill_questions.txt`, `people_questions.txt`; `backend/app/questions.py` (`plan`) |
| Score of a skill answer: cosine similarity for each key point, contradiction check, "right way round" check | `backend/app/matching.py` |
| What someone says about themselves: situation, action, result, reason, example | `backend/app/listening.py`; checked on `backend/tests/listening_cases.txt` |
| What each report number means | `backend/app/feedback.py` (`totals`: knowledge 70% and soft skills 30%, or half and half in an HR interview) |
| Scores, soft skills, feelings, advice | `backend/app/feedback.py` |
| Follow-ups, hints and explanations | `backend/app/interviewer.py`, and `talk.py` (local language model, its rules, fallback) |
| Sentiment and emotion of the words | `backend/app/words.py`; trained by `tools/words` |
| End of an answer, spoken requests | `frontend/src/lib/turns.js` |
| Eyes | `frontend/src/lib/gaze.js` (`pointOf`: where on the screen, `GazeMap`: what is learned about the person); weights fitted by `tools/face/measure/eyes.py`, checked by `eyes.mjs` there |
| Head, hands, posture | `frontend/src/lib/body.js` (rules), `camera.js` (the looking: face, body and hand finders take turns) |
| Pauses, loudness, number of words by the sound | `frontend/src/lib/pauses.js`; pitch in `pitch.js` |
| Steps of the interview in the browser | `frontend/src/lib/conversation.js`, with `recorder.js`; the page is `pages/Interview.jsx`, `components/Lobby.jsx` and `InterviewRoom.jsx` |
| Message instead of a blank page when a page breaks | `frontend/src/components/Rescue.jsx`, used in `main.jsx` |
| Voice emotion and confidence (SER) | `frontend/src/lib/tone.js` (sound to numbers), `voiceTone.js`, `voiceWorker.js` (model); `voice.onnx`, `voice.json`; trained by `tools/voice` (`cut.py`, `listen.py`, `train.py`; `said.py` and `ums.py` for the "um" layer), checked on ordinary talk by `measure/talk.mjs` |
| Face emotion (FER) | `frontend/src/lib/faceMood.js`, `faceWorker.js` (two models and `face.json`, off the page's main thread); last layer trained by `tools/face/retrain.py`, from numbers measured by `tools/face/measure`; `measure/people.html` shows what the site sees in people who simply talk |
| Are the soft skills right? | `tools/ratings`: `clips.py` gets rated webcam clips, `compare.py` compares |
| Locked steps | `frontend/src/App.jsx`, `components/Shell.jsx` |

Voice and face are read in the browser as four states (calm, upbeat, tense, low) and only those numbers are sent. The voice is compared with the person's own ordinary voice, from a line they read aloud before starting, and the face with their usual face, learned while they talk.

An interview is stored in the same tables as before: `Interview.role` is the title and `level` is short, full, hr or skill. `Answer.question_key` says what was asked: `s:` a skill question, `r:` a resume line or listed skill, `f:` a follow-up, `intro`, `b` and `m` a question about the person. `plan` uses these keys to avoid repeats, so don't renumber the questions about the person; add new ones at the end. Extra data sits in the JSON columns, so no migration was needed. Interviews from the old version still open.

## Rules to keep
- Never show an invented score. What isn't measured is None, left out of averages, and shown as "Not measured".
- Word voice and face results as how someone came across, never as what they felt.
- Key points stay on the server until the interview is finished.
- Sound, pictures and the resume file are never stored. Up to 12 lines about their own work are, with their skills; they see them on the skills page and can remove them.
- A new skill question needs all five parts: skill, difficulty, question, hint, key points. The hint must not give a key point away, and the tests check that each skill has two questions for every difficulty.
- `tone.js` is shared by training and the live page. If its features change, retrain with `tools/voice`.
- If the way something is measured changes, raise `METHOD` in `recorder.js` and `feedback.py`, so old readings aren't scored by new rules.
- Check a change to a scale or a model on ordinary people talking, not only on actors. That is where the old version failed.
- Leave the browser's sound cleaning off. The limits in `pauses.js`, `turns.js` and the "um" layer were set for sound without it.
- `security.py` must not hold a database connection while a request waits; that once froze the site at 30 people.
- Scoring was tuned on hand-written answers. Check changes on answers that weren't used for tuning.
- Moods and expressions stay a hint. On recordings made elsewhere the voice drops from 71% to 52% (mood) and from 85% to 62% (confidence), about 3 in 10 sad faces are named right, and surprise is almost never seen. Only real interview recordings, made with consent, would help.
- The eye weights and the score scales come from data for non-commercial use (see `THIRD_PARTY.md`). If the app is ever sold, set them again with other data.
- The language model may only ask one question, never praise or judge, and never come close to a key point (`talk.allowed`). Hints and explanations are written lines, because its own gave answers away.
- A change to `EMOTIONS` in `faceMood.js` must match `EXPRESSIONS` in `feedback.py` and the model's outputs.

## Known limits
- The language model gives up after 4 seconds, and written lines take over. On a busy computer that happens more.
- Only 70 technical skills. Other fields have the HR interview, but no questions about their work.
- The scorer can miss a good answer that uses very different words, and about 1 good answer in 20 was wrongly flagged as saying the opposite. Some mixed-up comparisons still pass, such as ArrayList and LinkedList, or WHERE and HAVING.
- Chrome sends speech to Google to turn it into text. The face, body and hand finders load from Google and jsDelivr when the interview page opens.
- Daily interview limits can be reset by deleting interviews.
- No password reset or email verification. Login attempt limits are per server process.
- No database migrations.
- The project is in a OneDrive folder and the disk is nearly full. Files went missing here before; a normal folder is safer.
- The data folders in the project root are the user's own and ignored by git. `fer face`, `raf face`, `firstimpression`, `reume dataset`, `hr interview`, `job` and `mpigaze` hold only folder names and a few label files, no pictures or texts. About half of `cream audio` is online-only in OneDrive. Only `cream audio` was used, for training; everything else came from public sets, listed in `THIRD_PARTY.md`.
- Many parallel jobs fill memory, Windows then grows its page file, and the disk runs out: open 2 test browsers at most.

## Next action
1. The user tries one interview with their own microphone and camera, and says what to change.
2. If they agree: commit on a branch, push, then deploy backend and frontend together (`DATABASE_URL`, `ALLOWED_ORIGINS`, `VITE_API_URL`).
