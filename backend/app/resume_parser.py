import io
import re
import unicodedata

from pypdf import PdfReader
from pypdf.errors import PyPdfError


class ResumeError(ValueError):
    """Message is safe to show to the user."""


# Label -> pattern. Case matters for names that are also ordinary words.
SKILLS: dict[str, str] = {
    name: rf"(?i:{re.escape(name)})"
    for name in (
        "Python", "JavaScript", "TypeScript", "Java", "C++", "C#", "Ruby", "PHP", "Scala", "Kotlin", "SQL", "HTML",
        "CSS", "Angular", "Django", "Flask", "FastAPI", "Spring Boot", "Laravel", "jQuery", "Bootstrap", "AWS",
        "Azure", "GCP", "Docker", "Kubernetes", "Jenkins", "Terraform", "Ansible", "Git", "Linux",
        "Machine Learning", "Deep Learning", "Computer Vision", "TensorFlow", "PyTorch", "Keras", "scikit-learn",
        "Pandas", "NumPy", "Hadoop", "Tableau", "Power BI", "MySQL", "MongoDB", "Redis", "SQLite", "Cassandra",
        "Elasticsearch", "GraphQL",
    )
} | {
    "React": r"React(?:\.?js)?|REACT|react(?:\.?js)",
    "Vue": r"(?i:vue(?:\.?js)?)",
    "Node.js": r"(?i:node\.?js)",
    "Go": r"Golang|golang|Go(?=\s*[,;|/•\n]|$)",
    "Rust": r"Rust",
    "Spark": r"(?:Apache |Py)?Spark",
    "NLP": r"NLP|(?i:natural language processing)",
    "PostgreSQL": r"(?i:postgres(?:ql)?)",
    "CI/CD": r"(?i:ci\s?/\s?cd)",
    "REST APIs": r"(?i:rest(?:ful)?\s+apis?)",
    # One letter is only a language inside a list, such as "C, C++" or "Languages: C and Java".
    "C": r"(?:(?<=[,:;|/•(])|(?<=[,:;|/•(] )|^)C(?=\s*(?:[,;|/•)&]|and\b|$))|C (?i:programming|language)",
    "DBMS": r"R?DBMS|(?i:database management systems?)",
    "Excel": r"(?i:(?:ms|microsoft)[ -]excel)|Excel(?!\s+(?:in|at)\b)",
    "Data Structures": r"(?i:data structures?)|DSA",
    "OOP": r"OOP(?:S|s)?|(?i:object[- ]oriented)",
    "Operating Systems": r"(?i:operating systems?)(?!\s*:)",  # With a colon it is a heading over Windows and Linux.
    "Computer Networks": r"(?i:computer network(?:s|ing)?)|CCNA",
    "System Design": r"(?i:system design)",
    "Software Testing": r"(?i:(?:software|unit|automated|automation|manual|regression|functional) testing|test automation|selenium|junit|pytest)",
    "Cyber Security": r"(?i:cyber[ -]?security|information security|network security|ethical hacking|penetration testing)",
}
_COMPILED = {name: re.compile(rf"(?<![\w+#])(?:{p})(?![\w+#])", re.MULTILINE) for name, p in SKILLS.items()}


def extract_text(filename: str, content: bytes) -> str:
    name = filename.lower()
    if name.endswith(".txt"):
        text = content.decode("utf-8", errors="replace")
    elif name.endswith(".pdf"):
        try:
            reader = PdfReader(io.BytesIO(content))
            text = "\n".join(page.extract_text() or "" for page in reader.pages[:20])
        except (PyPdfError, ValueError, KeyError, TypeError, AttributeError, RecursionError, OSError) as exc:
            raise ResumeError("This PDF can't be opened. It may be damaged or password-protected.") from exc
    else:
        raise ResumeError("Upload a PDF or .txt file.")
    text = unicodedata.normalize("NFKC", text)  # PDFs often hold "fi" as a single character.
    text = text.replace("\x00", "")  # Some PDFs hold these, and Postgres refuses them.
    check_length(text)
    return text


def check_length(text: str) -> None:
    if len(text.strip()) < 20:
        raise ResumeError("There is no readable text here. If your file is a scan, export a text PDF or paste the text.")


GROUPS: dict[str, tuple[str, ...]] = {
    "Languages": ("Python", "JavaScript", "TypeScript", "Java", "C", "C++", "C#", "Ruby", "PHP", "Scala", "Kotlin", "Go",
                  "Rust"),
    "Front end": ("HTML", "CSS", "React", "Vue", "Angular", "jQuery", "Bootstrap"),
    "Back end": ("Node.js", "Django", "Flask", "FastAPI", "Spring Boot", "Laravel", "REST APIs", "GraphQL"),
    "Databases": ("SQL", "DBMS", "MySQL", "PostgreSQL", "MongoDB", "Redis", "SQLite", "Cassandra", "Elasticsearch"),
    "Cloud and tools": ("AWS", "Azure", "GCP", "Docker", "Kubernetes", "Jenkins", "Terraform", "Ansible", "CI/CD",
                        "Git", "Linux"),
    "Data and AI": ("Machine Learning", "Deep Learning", "Computer Vision", "NLP", "TensorFlow", "PyTorch", "Keras",
                    "scikit-learn", "Pandas", "NumPy", "Hadoop", "Spark", "Tableau", "Power BI", "Excel"),
    "Computer science": ("Data Structures", "OOP", "Operating Systems", "Computer Networks", "System Design",
                         "Software Testing", "Cyber Security"),
}
WORK_LINES = 12  # The most lines about their work that are kept to ask about.
LONGEST_LINE = 32  # Words that can still be read back in a question.

# Headings that say which part of a resume a line belongs to.
_BULLET = r"^[\W_]*"
_SKILLS_HEADING = re.compile(_BULLET + r"(?:[\w&/]+\s+){0,3}(?:skills?|skill ?set|competenc(?:y|ies))\s*(?::|$)", re.I)
_TOOLS_HEADING = re.compile(_BULLET + r"(?:[\w&/]+\s+){0,2}(?:technologies|tech stack|tools|languages|frameworks|"
                            r"databases)\s*(?::|$)", re.I)
_WORK_HEADING = re.compile(_BULLET + r"(?:[\w&/]+\s+){0,3}(?:experience|employment|work history|projects?|"
                           r"internships?|publications?)(?:\s+(?:undertaken|done|completed|details|summary|(?:and|&)\s+\w+))?\W*$", re.I)
_EXTRA_HEADING = re.compile(_BULLET + r"(?:[\w&/-]+\s+){0,3}(?:achievements?|awards?|activities|leadership|volunteer(?:ing)?(?: work| experience)?|"
                            r"positions? of responsibility|responsibilities)(?:\s+(?:and|&)\s+\w+)?\W*$", re.I)
_OTHER_HEADING = re.compile(_BULLET + r"(?:[\w&/]+\s+){0,2}(?:education|qualifications?|certifications?|certificates?|"
                            r"courses?|coursework|summary|objective|profile|interests|hobbies|"
                            r"references|declaration|strengths|personal details|languages known)\W*$", re.I)


# A line about doing something, such as "Built a library site" or "Working on a chatbot".
_VERBS = ("work|build|develop|design|creat|lead|manag|implement|maintain|writ|test|help|teach|organi[sz]|analy[sz]|train|deploy|automat|"
          "integrat|support|collaborat|research|present|improv|optimi[sz]|coordinat|handl|perform|prepar|conduct|mentor|migrat|configur|"
          "monitor|solv|publish|volunteer|review|assist|participat|collect|reduc|increas|deliver|ensur|provid|fix")
_DOING = re.compile(rf"(?:(?:i|we)(?:['’]ve| have)? |\w+ly )?(?:\w{{2,}}ed|(?:{_VERBS})(?:e|es|s|ing)?|us(?:es?|ing)|built|led|made|ran|won|wrote|"
                    r"rewrote|set|took|taught|held|grew|cut|gave|got|kept|spoke|drew|met|sold|responsible for|in charge of)\b", re.I)
_JOB = re.compile(r"(?:(?!(?:an?|the|as|my|our|with) )[\w-]+ ){1,3}(?:intern|engineer|developer|analyst|associate|assistant|manager|trainee|executive|"
                  r"specialist|consultant|tester|designer|administrator|architect|officer|scientist)\b", re.I)
_DATES = re.compile(r"\b(?:19|20)\d\d\s*(?:-|–|—|to|till|until)\s*(?:\w+[ ,']*)?(?:(?:19|20)\d\d|present|current|now|date)\b", re.I)
_LABEL = re.compile(r"(?:tech\w*|tools?|languages?|frameworks?|stack|environment|software|hardware|platforms?|skills?|role|duration|team size|domain|"
                    r"client|location|databases?|front ?-?end|back ?-?end|key ?words?|responsibilities)\b[^:]{0,25}[:–-]", re.I)


def _sections(text: str) -> tuple[list[str] | None, list[str]]:
    """The lines about jobs and projects, or None when the resume has no such section, and those about achievements and activities."""
    section, work, extra = "", None, []
    for line in text.splitlines():
        if _WORK_HEADING.match(line):
            section, work = "work", work or []
            work.append("")
        elif _SKILLS_HEADING.match(line) or (section != "work" and _TOOLS_HEADING.match(line)):
            section = "skills"
        elif _EXTRA_HEADING.match(line):
            section = "extra"
            extra.append("")
        elif _OTHER_HEADING.match(line):
            section = "other"
        elif section in {"work", "extra"}:
            (work if section == "work" else extra).append(line)
    width = min(max(map(len, text.splitlines()), default=0), 130)
    return _whole(work, width) if work is not None else None, _whole(extra, width)


def _whole(lines: list[str], width: int) -> list[str]:
    """A PDF breaks sentences over several lines. This puts them back together, one sentence to a line."""
    found, before = [], ""
    for line in map(str.strip, lines):
        unfinished = re.search(r"(?:,|\b(?:and|or|with|of|in|to|for|the|a|an|by|using|from|on|at|as))$", before, re.I)
        full = len(before) >= 0.88 * width and before[-1] not in ".!?:;"  # It was probably broken because there was no more room.
        new = re.match(r"[^\w\s\"'(]|\d{1,2}[.)] ", line) or _LABEL.match(line) or _DATES.search(before)
        if line and before and not new and (line[0].islower() or unfinished or full and not _DOING.match(line)):
            found[-1] = f"{found[-1]} {line}"
        else:
            found.append(line)
        before = line
    return [part for line in found for part in re.split(r"(?<=\w\w[.!?])\s+(?=[A-Z])", line)]


def analyse(text: str) -> list[dict]:
    """The skills found, and whether each one appears in the work or project sections.

    `used` is None when the resume has no such section, because then there is nothing to tell from.
    """
    work, _ = _sections(text)
    lines = [clean for line in work or [] if (clean := _shown(line))]
    used = set(find_skills("\n".join(work or [])))
    return [{"name": name, "used": name in used if work is not None else None,
             "evidence": max((x for x in lines if _COMPILED[name].search(x)), key=_worth, default=None)}
            for name in find_skills(text)]


def work_lines(text: str) -> list[str]:
    """What the person says they did, in the order of the resume, for questions about their own work."""
    work, extra = _sections(text)
    lines = []
    for line in [*(work or []), *extra]:
        clean = _shown(line)
        if not clean or clean in lines or _LABEL.match(clean) or _JOB.match(clean) or _DATES.search(clean):
            continue
        if _DOING.match(clean) or line not in extra and find_skills(clean) and clean.count(",") < 3:
            lines.append(clean)
    best = sorted(lines, key=lambda x: not _DOING.match(x))[:WORK_LINES]
    return [line for line in lines if line in best]


def _shown(line: str) -> str | None:
    """A line that can be read back to the person: a full enough phrase, with no contact details in it."""
    line = re.sub(r"\s+", " ", re.sub(r"^(?:[\W_]|\d{1,2}[.)]\s)+", "", line)).strip()
    if re.search(r"@|https?:|www\.|\d[\d\s()-]{8,}", line):
        return None
    if len(words := line.split()) > LONGEST_LINE:  # Stop at the end of a part, not in the middle of one.
        start = " ".join(words[:LONGEST_LINE])
        line = start[:max(start.rfind(mark) for mark in (". ", ", ", "; "))]
    if len(line.split()) < 5:
        return None
    return line if line[-1] in ".!?" else line.rstrip(" ,;:-–") + "."


def _worth(line: str) -> tuple[bool, int]:
    """Prefers lines about doing something over lists of tools."""
    return bool(_DOING.match(line)), -line.count(",")


def find_skills(text: str) -> list[str]:
    return [name for name, pattern in _COMPILED.items() if pattern.search(text)]
