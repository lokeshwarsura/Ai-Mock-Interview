# Interview practice redesign: plan

**Spec:** ../specs/2026-12-29-interview-practice-redesign-design.md
**Stack:** FastAPI, SQLAlchemy, anthropic SDK, pypdf; React 19, Vite, react-router, MediaPipe Face Landmarker.

## Review focus
- Empty answer never reaches the AI and scores 0
- One user can never read or change another user's data
- Scoring failure or restart leaves a retry, never a stuck or invented score
- Scanned or no-skill resume gives an honest message
- Browser without speech recognition, camera or mic can still finish

## Tasks
- [x] 1. Backend foundation: config, models, auth (`security.py`, `routers/auth.py`)
- [x] 2. Pure logic: `questions.py`, `delivery.py`, `resume_parser.py`
- [x] 3. Scoring: `scoring.py` (Claude), background scoring and retry
- [x] 4. Routes: interviews, resumes; remove old services and models
- [x] 5. Frontend foundation: API client, auth, routes, design tokens
- [x] 6. Setup, device check, interview
- [x] 7. Report with highlighted transcript, progress, account
- [x] 8. Browser test of the full flow; README and HANDOFF update
