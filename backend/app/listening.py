"""What an answer about the person themselves contains, found with plain word rules.

The models in matching.py were worse at this. Speech recognition leaves out most punctuation, so nothing here relies on it.
On answers that were labelled by hand and not used to write the rules, they were right 96% of the time. The older rules for
stories were right 80% of the time, and missed most endings. backend/tests/listening_cases.txt holds those answers.
"""

import re

_IRREGULAR = ("built|made|wrote|set|led|ran|took|found|did|got|gave|put|went|kept|chose|began|taught|split|spoke|met|sent|showed|cut|"
              "drew|broke|brought|rewrote|sat|let|rang|spent|sold|bought|held|won|came|stood|lent|paid|left|drove|told|read|ate|swam|flew")
_REGULAR = r"(?!need\b|feed\b|speed\b|indeed\b)\w{2,}ed"
_DID = rf"(?:{_REGULAR}|{_IRREGULAR})"
_PAST = rf"(?:{_DID}|was|were|had|thought|said|knew|saw|felt|fell|grew|lost|died|became|wanted|meant)"
_HOW = r"(?:\w+ly |also |then |first |just |all |still |even |never |now |quickly |really )*"
_MONTH = r"(?:january|february|march|april|may|june|july|august|september|october|november|december|20\d\d)"
_NUMBER = r"(?:one|two|three|four|five|six|seven|eight|nine|ten|twelve|twenty|\d+)"
_OTHERS = r"(?:it|he|she|they|people|everyone|everybody|nobody|no one|none|users|customers|visitors|students)"
# "He told me that it was slow" is part of the situation, not the end of the story.
_NOT_TOLD = "".join(rf"(?<!\b{word} )" for word in ("that", "because", "when", "how", "why", "what", "if", "while", "where", "thought", "said", "knew", "as", "which", "who", "than"))

ACTION = re.compile(
    rf"\bi(?:['’]ve| have)? {_HOW}(?!liked|loved|enjoyed|hoped|agreed|believed|wanted|needed|noticed|promised|hated|used to|got (?:sick|ill|nervous|stuck)|forgot)"
    rf"{_DID}\b", re.I)
SITUATION = re.compile(
    r"\b(?:last|ago|when|while|during|once|(?:at|in|on|for) (?:my|our|the|a) (?:\w+ ){0,2}(?:job|work|company|internship|college|school|university|class|lab|project|team|event|project|exams?)"
    r"|our|project|team|company|college|university|client|customer|internship|deadline|at work|20\d\d|halfway)\b"
    rf"|\bi (?:had to|wanted to|was asked|promised|needed to)\b", re.I)
_SET_UP = re.compile(rf"\b(?:my|the|a|an|one|two|three|some|nobody|no one|everyone|we|they|he|she|it|exams) (?:[\w'’]+ ){{0,3}}?{_PAST}\b", re.I)
_ENDED = re.compile(
    r"\d+\s*(?:%|percent|times|x\b)|\b(?:result|outcome|in the end|finally|eventually|turned out|worked out|reduced|increased|improved|dropped"
    r"|saved|faster|succeeded|launched|delivered|won|half|twice|doubled?|on time|early|solved|got (?:it )?(?:fixed|back|done)|by the end|(?:day|week|month|year)s? later"
    r"|since then|ever since|from then on|to this day|went live|under budget|highest|first place|by (?:then|\w+day|the (?:evening|morning|next \w+)))\b", re.I)
_AFTERWARDS = re.compile(
    rf"{_NOT_TOLD}\b{_OTHERS} {_HOW}(?:{_PAST}|didn['’]t|has|have|use|uses|laughed|agreed)\b"
    rf"|\b(?:and|so|but|then|now|after that) (?:my|our|the|his|her|their|{_NUMBER}) (?:[\w'’]+ ){{1,2}}?{_HOW}(?:{_PAST}|has|have|is|are|now)\b"
    rf"|\bthe [\w'’]+ (?:have|has) (?:\w+ed|been|gone)\b|\bthe [\w'’]+ (?:was|were) (?:gone|fixed|ready|happy|back)\b"
    r"|\bnow (?:it|she|he|they|we|i|the|my|our)\b|\bafter that\b"
    r"|\bwe (?:\w+ly |still |all |then |never |even )*(?:got|won|shipped|finished|passed|presented|handed|managed|kept|stayed|agreed|had|were|went with|lost|made it|never)\b"
    r"|\bi (?:\w+ly |still |even )*(?:passed|managed|finished|succeeded|learn(?:ed|t)|did it|was the one|made it|still)\b", re.I)


def story(answer: str) -> dict:
    """Which parts of a good example an answer has: the situation, the person's own actions and the result."""
    acted = ACTION.search(answer)
    before, after = (answer[:acted.start()], answer[acted.end():]) if acted else (answer, "")
    return {
        "situation": bool(SITUATION.search(answer) or _SET_UP.search(before)),
        "action": bool(acted),
        "result": bool(_ENDED.search(answer) or _AFTERWARDS.search(after)),
    }


_PLACE = r"(?:job|work|company|place|office|internship|college|school|university|class|lab|team|project|club|hackathon|thesis|studies|course|year|group)"
_REASON = (
    rf"\b(?:because|since (?!last|then|{_MONTH}|\d|i was|we were|childhood|school)|so (?:that|we|i|it|they|people|nobody|everyone|everybody|you|the)\b|otherwise"
    r"|which is why|that(?:['’]s| is| was) why|the reason|as i(?:['’]m| am| find| have)|(?:matters?|important|means a lot) (?:\w+ ){0,3}to me|i care about"
    r"|(?:it|that|this|which|always|really) (?:makes?|made|gives?|gave|calms?) (?:me|us|everyone)|taught me|helps? (?:me|us|with|other|people|in|at)|useful|if you)\b")
SIGNS = {kind: re.compile(pattern, re.I) for kind, pattern in {
    "reason": _REASON,
    "liking": _REASON + r"|\bi (?:\w+ly |just |also |always |still )*(?:like|love|enjoy|prefer|care|need|feel)\b",
    "example":
        r"\b(?:for (?:example|instance)|like when|once|used to|ago|last (?:week(?:end)?|month|year|summer|winter|spring|autumn|semester|term|night|diwali|christmas)"
        rf"|in {_MONTH}|{_NUMBER} (?:years|months|summers|weeks)|my (?:first|last|previous) \w+ (?:was|were))\b"
        rf"|\b(?:in|at|on|during|from|for|like) (?:my|our) (?:[\w'’-]+ ){{0,3}}{_PLACE}\b(?=.*\b{_PAST}\b)|\bwhen (?:i|we) (?:was|were|had|did|worked|built|got|started)\b"
        rf"|\b(?:i|we) (?:\w+ly |also |then |just )?{_PAST}\b(?=.*\b(?:our|my|the|a|an)\b)",
    "step":
        r"\bi(?:['’]m| am) (?:\w+ly |also |now |already )*(?:learning|working|practi[cs]ing|reading|taking|doing|trying|studying|training|building|preparing|writing"
        r"|asking|getting|using|teaching|giving|leading)\b|\bi(?:['’]ve| have) (?:\w+ly |also |now |already )*(?:started|been|begun|joined|signed)\b"
        r"|\bi (?:now|try to|make sure|record|write down|mentor)\b|\bnow i\b|\bthese days\b|\bat the moment\b|\bright now\b|\bsince then i\b"
        r"|\bso (?:now )?i (?:now |always )?(?:set|try|ask|write|make|use|plan|start|check|keep)\b",
}.items()}


def signs(wanted: str, answer: str) -> list[dict]:
    """`wanted` comes from people_questions.txt: "reason = Why that suits you; example = One time it happened"."""
    found = []
    for part in filter(None, (p.strip() for p in wanted.split(";"))):
        kind, text = (p.strip() for p in part.split("=", 1))
        heard = story(answer)["result"] if kind == "result" else bool(SIGNS[kind].search(answer))
        found.append({"text": text, "cover": "covered" if heard else "missed", "part": kind})
    return found
