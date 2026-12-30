"""What the people in the AMI meetings really said, word by word with times, for the recordings that listen.py and ums.py read.

python said.py <ami_public_manual_1.6.2.zip> <folder of recordings> <seconds skipped at their start> <out.json>
Recordings are named <meeting>_<headset number>.wav. Both the sound and the words are at groups.inf.ed.ac.uk/ami (CC BY 4.0).
"""
import json, re, sys, wave, zipfile
from pathlib import Path

book, skip, out = zipfile.ZipFile(sys.argv[1]), float(sys.argv[3]), {}
text = lambda name: book.read(name).decode("latin1")
meetings = text(next(n for n in book.namelist() if n.endswith("meetings.xml")))
for path in sorted(Path(sys.argv[2]).glob("*.wav")):
    meeting, headset = path.stem.split("_")
    entry = re.search(rf'<meeting\b[^>]*observation="{meeting}".*?</meeting>', meetings, re.S)[0]
    person = next(re.search(r'nxt_agent="(\w)"', s)[1] for s in re.findall(r"<speaker\b[^>]*>", entry) if f'channel="{headset}"' in s)
    with wave.open(str(path)) as w: length = w.getnframes() / w.getframerate()
    words = []
    for about, word in re.findall(r"<w\b([^>]*)>([^<]*)</w>", text(f"words/{meeting}.{person}.words.xml")):
        times = [re.search(rf'{k}time="([\d.]+)"', about) for k in ("start", "end")]
        if all(times) and 'punc="true"' not in about and 0 <= float(times[0][1]) - skip < length:
            words.append([round(float(t[1]) - skip, 2) for t in times] + [word.replace("&#39;", "'")])
    out[path.name] = sorted(words)
json.dump(out, open(sys.argv[4], "w")); print(sum(map(len, out.values())), "words of", len(out), "people")
