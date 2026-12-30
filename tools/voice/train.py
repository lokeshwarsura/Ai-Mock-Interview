"""Trains the mood and confidence layers over the speech model and measures them on people they have never heard.

python train.py <CREMA-D numbers.npz> <ordinary speech numbers.npz> <out: frontend/public/models/voice.json> [RAVDESS numbers.npz, only to test]
Actors alone are not enough: a layer that has only heard them takes ordinary talk for low, tense or unsure in half of all moments.
"""
import json, re, sys
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import balanced_accuracy_score, roc_auc_score

CREMA = {"NEU": "neutral", "HAP": "happy", "ANG": "angry", "FEA": "fear", "SAD": "sad"}
RAVDESS = {"01": "neutral", "02": "neutral", "03": "happy", "04": "sad", "05": "angry", "06": "fear"}
MOOD = {"neutral": 0, "happy": 1, "angry": 2, "fear": 2, "sad": 3}  # calm, upbeat, tense, low
TARGETS = {"mood": (lambda lab: np.array([MOOD[l] for l in lab]), 0),  # and what ordinary speech counts as
           "confidence": (lambda lab: (~np.isin(lab, ["fear", "sad"])).astype(int), 1)}  # unsure, assured
ORDINARY = 0.5  # Together, ordinary speech weighs half as much as the actors.
FOLDS = 4

def acted(path):
    data = np.load(path); who, lab = [], []
    for name in (re.split(r"[\\/]", str(p))[-1][:-4] for p in data["P"]):
        parts = name.split("-") if "-" in name else name.split("_")
        who.append(parts[6] if "-" in name else parts[0]); lab.append((RAVDESS if "-" in name else CREMA).get(parts[2], ""))
    who, lab, X = np.array(who), np.array(lab), data["F"].astype(np.float32); known = lab != ""; who, lab, X = who[known], lab[known], X[known]
    # Compare each person with their own ordinary voice, because voices differ more than moods do.
    # Half of their calm clips set that baseline and are then left out, so they can't make the result look better.
    keep, change = np.zeros(len(lab), bool), X.copy()
    for w in set(who):
        mine = who == w; calm = np.where(mine & (lab == "neutral"))[0][::2]
        if len(calm) >= 2: change[mine] -= X[calm].mean(0); keep |= mine; keep[calm] = False
    return who[keep], lab[keep], change[keep]

def ordinary(path, first):
    """Every person compared with two moments of their own: the first two, as in the app, or a few random pairs."""
    data = np.load(path); names, X, rng = data["P"], data["F"].astype(np.float32), np.random.default_rng(0); who, change = [], []
    for w in np.unique(names):
        mine = np.where(names == w)[0]
        if len(mine) < 6: continue
        for pair in [mine[:2]] if first else [rng.choice(mine, 2, replace=False) for _ in range(4)]:
            rest = np.setdiff1d(mine, pair); who += [w] * len(rest); change.append(X[rest] - X[pair].mean(0))
    return np.array(who), np.concatenate(change)

def fit(X, y, plain, usual):
    """Weights and offsets, one row for each outcome. `plain` is ordinary speech, whose outcome is `usual`."""
    count = np.bincount(y); weight = np.r_[len(y) / len(count) / count[y], np.full(len(plain), ORDINARY * len(y) / len(plain))]
    X, y = np.vstack([X, plain]), np.r_[y, np.full(len(plain), usual)]; m, s = X.mean(0), X.std(0) + 1e-6
    c = LogisticRegression(alpha=1 / 0.003, max_iter=300).fit((X - m) / s, y, sample_weight=weight); w = c.coef_ / s; b = c.intercept_ - w @ m
    return (np.vstack([0 * w, w]), np.r_[0, b]) if len(w) == 1 else (w, b)

def shares(X, layer):
    z = X @ layer[0].T + layer[1]; e = np.exp(z - z.max(1, keepdims=True)); return e / e.sum(1, keepdims=True)

def split(who):
    order = list(np.random.default_rng(0).permutation(sorted(set(who)))); return np.array([order.index(w) % FOLDS for w in who])

def report(name, y, p):
    extra = f", AUC {roc_auc_score(y, p[:, 1]):.3f}" if p.shape[1] == 2 else ""
    print(f"  {name}: right {np.mean(p.argmax(1) == y):.3f}, balanced {balanced_accuracy_score(y, p.argmax(1)):.3f}{extra}; read as each {np.round([[np.mean(p[y == k].argmax(1) == j) for j in range(p.shape[1])] for k in range(p.shape[1])], 2).tolist()}")

if __name__ == "__main__":
    who, lab, X = acted(sys.argv[1]); names, plain = ordinary(sys.argv[2], False); asked, talk = ordinary(sys.argv[2], True)
    print(len(lab), "acted clips of", len(set(who)), "people,", len(talk), "ordinary moments of", len(set(asked)))
    a, b = split(who), split(names); same = dict(zip(names, b)); t = np.array([same[w] for w in asked]); out = {}; kept = {"who": who, "lab": lab, "talker": asked}
    if len(sys.argv) > 4: _, other, Z = acted(sys.argv[4])
    for name, (target, usual) in TARGETS.items():
        y = target(lab); p, q = np.zeros((len(y), y.max() + 1)), np.zeros((len(talk), y.max() + 1))
        for i in range(FOLDS):
            layer = fit(X[a != i], y[a != i], plain[b != i], usual); p[a == i] = shares(X[a == i], layer); q[t == i] = shares(talk[t == i], layer)
        print(name); report("actors, new people", y, p); print("  ordinary speech, new people: read as each", np.round(np.bincount(q.argmax(1), minlength=q.shape[1]) / len(q), 3).tolist())
        layer = fit(X, y, plain, usual); out[name] = {"weights": layer[0].round(5).tolist(), "offsets": layer[1].round(4).tolist()}
        if len(sys.argv) > 4: report("actors recorded elsewhere", target(other), shares(Z, layer))
        kept |= {f"{name}_acted": p, f"{name}_talk": q}
    json.dump(out, open(sys.argv[3], "w"), separators=(",", ":")); np.savez("held_out.npz", **kept)
