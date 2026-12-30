"""Trains a layer that hears "um" and "uh", which browsers leave out of the text, and tests it on people from other meetings.

python ums.py <voice.onnx> <folder of recordings> <said.json> <voice.json to add the layer to>

Half of the examples get a steady noise, because a layer that only knows quiet rooms hears a third of the "um"s next to a fan. Each moment goes
in together with the average of its three seconds, which tells how that room and that voice sound.
"""
import json, re, sys, tempfile
from multiprocessing import Pool
from pathlib import Path
import numpy as np
import listen

UM = re.compile(r"^(u+h*m+|u+h+|e+r+m?|eh)$", re.I)
OTHER = re.compile(r"^(h*m+|mm.*|uh-?huh|ah|oh)$", re.I)  # Said to someone who is talking. Neither an "um" nor a word.
SMOOTH, SHORTEST, FOLDS = 5, 8, 4  # In steps of 20 ms. frontend/src/lib/tone.js uses the first two as well.
TESTS = {"quiet": None, "fan at 20 dB": 20, "fan at 12 dB": 12}  # How far the noise is below the voice.

level = lambda s: np.sqrt((s[:len(s) // 320 * 320].reshape(-1, 320) ** 2).mean(1) + 1e-12)

def noise(n, rng):
    """A steady noise of any colour: a fan, an air conditioner, far-off traffic, a hissing microphone."""
    f = np.fft.rfftfreq(n, 1 / listen.RATE); s = (rng.normal(size=len(f)) + 1j * rng.normal(size=len(f))) / np.maximum(f, 60) ** rng.uniform(0, 1.2) * (f > 40)
    if rng.random() < 0.5: s *= 1 + 3 * np.exp(-((np.log(np.maximum(f, 1)) - np.log(rng.uniform(150, 3000))) / 0.4) ** 2)
    x = np.fft.irfft(s, n); return (x / np.sqrt((x ** 2).mean())).astype(np.float32)

def windows(path, words, below, seed):
    """Every three seconds in which this person talks: where they start, what was speech, what the page takes for speech, the words, the rows."""
    x, rng = listen.read(path), np.random.default_rng(seed); loud = level(x); own, kind = np.quantile(loud, 0.97), np.zeros(len(x) // 320 + 1, np.int8)
    voice = np.sqrt((loud[loud > 0.2 * own] ** 2).mean())
    for start, end, word in words: kind[int(start * 50):max(int(end * 50), int(start * 50) + 1)] = 1 if UM.match(word) else 2 if OTHER.match(word) else 3
    for i in range(0, len(x) - listen.SIZE + 1, listen.SIZE):
        w = x[i:i + listen.SIZE]; now = level(w); peak = np.quantile(now, 0.95)
        if peak < 0.35 * own or (now > 0.2 * own).mean() < 0.1: continue  # Someone else, or silence.
        talk = on = now > 0.15 * peak
        if below is not None:
            w = w + noise(len(w), rng) * voice * 10 ** (-(rng.uniform(*below) if isinstance(below, tuple) else below) / 20); now = level(w); on = now > 0.15 * np.quantile(now, 0.95)
        rows = listen.session.run(None, {"input_features": listen.log_mel(w)[None]})[0][0]
        yield i // 320, talk, on, kind[i // 320:i // 320 + 150], np.hstack([rows, np.repeat(rows[on].mean(0)[None], len(rows), 0)])

def sample(job):
    path, words, below, seed, out = job; rng, ums, rest = np.random.default_rng(seed), [], []
    for _, talk, on, kind, rows in windows(path, words, below, seed):
        ums.append(rows[(kind == 1) & talk]); k = np.where((kind != 1) & (kind != 2) & on)[0]; rest.append(rows[rng.choice(k, len(k) // 12, replace=False)])
    np.savez(out, ums=np.concatenate(ums)[::2].astype(np.float16), rest=np.concatenate(rest).astype(np.float16)); return out

def fit(paths):
    from sklearn.linear_model import LogisticRegression
    parts = [np.load(p) for p in paths]; ums, rest = (np.concatenate([p[k] for p in parts]).astype(np.float32) for k in ("ums", "rest")); X = np.vstack([ums, rest]); m, s = X.mean(0), X.std(0) + 1e-6
    c = LogisticRegression(alpha=100, class_weight="balanced", max_iter=200).fit((X - m) / s, np.r_[np.ones(len(ums)), np.zeros(len(rest))])
    w = c.coef_[0] / s; return w.astype(np.float32), float(c.intercept_[0] - w @ m)

def score(job):
    path, words, below, seed, w, b = job; return [(at, on, (rows @ w + b).astype(np.float32)) for at, _, on, _, rows in windows(path, words, below, seed)]

def runs(on, z, cut):
    """The stretches that sound like an "um": where they start and end, in steps of 20 ms."""
    high, found, start = np.convolve(np.where(on, z, -9.0), np.ones(SMOOTH) / SMOOTH, "same") > cut, [], None
    for i, h in enumerate([*high, False]):
        if h and start is None: start = i
        if not h and start is not None:
            if i - start >= SHORTEST: found.append((start, i))
            start = None
    return found

def report(name, jobs, tested):
    for cut in (1, 1.5, 2):
        total = right = wrong = 0; rates = []
        for (_, words), rows in zip(jobs, tested):
            heard = {at for at, *_ in rows}; mine = [w for w in words if int(w[0] * 50) // 150 * 150 in heard]; ums = [w for w in mine if UM.match(w[2])]; got = set(); count = 0
            for at, on, z in rows:
                for a, b in runs(on, z, cut):
                    a, b = (at + a) / 50, (at + b) / 50; count += 1; near = [i for i, w in enumerate(ums) if a < w[1] + 0.1 and b > w[0] - 0.1]
                    if near: got.add(near[0])
                    else: wrong += 1
            total += len(ums); right += len(got); words_ = sum(not UM.match(w[2]) and not OTHER.match(w[2]) for w in mine)
            if words_ >= 80: rates.append((100 * len(ums) / words_, 100 * count / words_))
        r = np.array(rates); print(f"{name}, cut {cut}: finds {right / total:.0%} of {total}, right {right / (right + wrong):.0%}, counts {(right + wrong) / total:.2f} for each real one; rate per person r {np.corrcoef(r.T)[0, 1]:.2f} over {len(r)} people", flush=True)

if __name__ == "__main__":
    said = json.load(open(sys.argv[3])); jobs = [(str(Path(sys.argv[2]) / n), w) for n, w in said.items()]
    meetings = [n.split("_")[0] for n in said]; order = sorted(set(meetings)); fold = [order.index(m) % FOLDS for m in meetings]
    with tempfile.TemporaryDirectory() as folder, Pool(12, listen.load, (sys.argv[1],)) as pool, Pool(4) as few:  # The samples are too large to pass around.
        halves = [(*j, below, 1000 * k + i, f"{folder}/{k}_{i}.npz") for k, below in enumerate((None, (3, 30))) for i, j in enumerate(jobs)]
        parts = pool.map(sample, halves, chunksize=1); groups = [[p for p, f in zip(parts, 2 * fold) if f != k] for k in range(FOLDS)] + [parts]
        *layers, (w, b) = few.map(fit, groups, chunksize=1)
        tested = pool.map(score, [(*j, below, 5000 + i, *layers[f]) for below in TESTS.values() for i, (j, f) in enumerate(zip(jobs, fold))], chunksize=1)
    for k, name in enumerate(TESTS): report(name, jobs, tested[k * len(jobs):(k + 1) * len(jobs)])
    layer = json.load(open(sys.argv[4])); layer["um"] = {"weights": w.round(5).tolist(), "offset": round(b, 4)}
    json.dump(layer, open(sys.argv[4], "w"), separators=(",", ":"))
