# Realistic interviewer (2026-12-29)

**Asked for:** "make it more professional and a realistic interviewer". The choices below are the builder's, for the owner to correct.

| Area | Decision |
|---|---|
| Shape | Greeting, "tell me about yourself", 3 or 5 main questions with follow-ups, "what would you like to ask me?", sign-off. All answers are scored |
| Interviewer | One persona, Alex, shown as an illustration and labelled as an AI interviewer. Job title follows the role |
| Voice | The browser's built-in speech, always with captions, can be muted |
| Turn-taking | The mic opens when Alex stops talking. The person presses "I'm done". Alex steps in after 3 minutes |
| Follow-ups | Claude writes them from the actual answer: at most one per question, 2 or 3 per interview. Without Claude, or if it's slow, a fixed probe is used only when the answer is short or a story has no result |
| Neutral manner | Alex never says whether an answer was right |
| No editing | Spoken answers go in as heard. If nothing was heard, Alex asks again |
| Report | Adds a summary across answers; follow-ups sit under their question |

**Approaches considered:** live conversation with a real-time voice model (most natural; needs another paid provider), a realistic video avatar (costly per minute, slow), and browser voice with Claude writing the replies (chosen: no extra cost beyond Claude).
