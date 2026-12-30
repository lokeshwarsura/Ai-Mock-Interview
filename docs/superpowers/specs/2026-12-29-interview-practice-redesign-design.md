# Interview practice redesign (approved 2026-12-29)

**Who it's for:** real people practising for job interviews.
**Rule:** every number shown is measured from what the person did. If it wasn't measured, say so.

## Flow
Sign up -> choose role, level, optional resume -> check mic and camera -> 3 or 5 questions -> report -> progress over time.

## Decisions
| Area | Decision |
|---|---|
| Answer scoring | Claude scores accuracy, completeness, clarity, structure from 0 to 5, each with a reason and a quote. A quote not found in the transcript is dropped. Also gives a stronger answer and one next step |
| Empty or skipped answer | 0, with no AI call |
| No API key, or scoring failed | Shown as "not scored", with a retry. Never an estimated score |
| Overall score | Mean of all questions, out of 100. Shown only once every question is settled |
| Delivery | Words per minute, pauses, clear filler words. Spoken answers only |
| Camera | Optional, off by default. Processed in the browser; only two percentages are sent: face in frame, facing the screen |
| Removed | Emotion, personality, "confidence", grammar score, sandbox tab, the three old models |
| Questions | By role, level and resume skills; recently seen questions avoided; ideal answers hidden until the report |
| Resume | Real PDF text extraction. Only file name and skills are stored. No skills found is reported as such |
| Privacy | Accounts; every record belongs to one user; delete interview, delete account |
| Cost control | Daily interview limit per user (default 10) |
| Speech-to-text | Browser speech recognition, with typing as the fallback. The page says the browser may send audio to its own provider |

## Approaches considered
1. **Claude scores answers (chosen):** understands correct answers in different words; needs a paid key.
2. Retrained local models: no running cost, but the datasets are gone and they can't judge correctness.
3. Keyword overlap: free, but it is what made the old scores wrong.

## Not included
Password reset by email, dark mode, payments, employer features.

## Look
Marked-up paper: ballpoint-blue ink on white, with four highlighter colours, one per scoring criterion. The report shows the person's own words highlighted where the feedback applies. Serif for spoken words, sans for the interface.
