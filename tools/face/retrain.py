"""Trains one last layer over the two face models and MediaPipe's small movements, on FER2013 photos and CREMA-D videos.

python retrain.py <photos.npz> <video.npz> <folder with face.onnx and face2.onnx> <folder out>

photos.npz: plus, hse (the models' inner numbers from features.py), moves (52 blendshapes, -1 where no face was found), y, and the same for
the test photos with _t. video.npz: the same three for 5 frames of each clip, y, and who. measure/ holds the pages that measured the faces.
y: neutral, happy, surprised, sad, angry, disgusted, afraid. The videos have no surprised faces, so those come from the photos alone.

A face in a video is compared with the same person's resting face (two calm clips, left out of the results). A photo has none, so it is
compared with the average calm photo. The layer is a plain sum, so each model keeps its own part and the page adds them up.
"""
import json, sys, warnings
import numpy as np, onnx
from onnx import numpy_helper
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import confusion_matrix
from sklearn.model_selection import GroupKFold

warnings.filterwarnings("ignore", category=FutureWarning)
STATE = np.array([0, 1, 1, 3, 2, 2, 2])  # calm, upbeat, tense, low
OLD, TRUST, MOVES_COUNT = 0.3, 0.85, 3  # Chosen on held-out people: how much of the photo-only layer stays, and TRUST in faceMood.js.
LEAN = np.array([0, -0.05, -0.03, 0.11, 0.07, 0.24, 0.07])  # Without it, sad, angry and afraid faces are too often called neutral. Also chosen on held-out people.
# With neutral at -0.4 these actors score a little better, but then people who just look at their own laptop are called sad in 1 look out of 5.
NAMES = ["_neutral", "browDownLeft", "browDownRight", "browInnerUp", "browOuterUpLeft", "browOuterUpRight", "cheekPuff", "cheekSquintLeft", "cheekSquintRight", "eyeBlinkLeft", "eyeBlinkRight", "eyeLookDownLeft", "eyeLookDownRight", "eyeLookInLeft", "eyeLookInRight", "eyeLookOutLeft", "eyeLookOutRight", "eyeLookUpLeft", "eyeLookUpRight", "eyeSquintLeft", "eyeSquintRight", "eyeWideLeft", "eyeWideRight", "jawForward", "jawLeft", "jawOpen", "jawRight", "mouthClose", "mouthDimpleLeft", "mouthDimpleRight", "mouthFrownLeft", "mouthFrownRight", "mouthFunnel", "mouthLeft", "mouthLowerDownLeft", "mouthLowerDownRight", "mouthPressLeft", "mouthPressRight", "mouthPucker", "mouthRight", "mouthRollLower", "mouthRollUpper", "mouthShrugLower", "mouthShrugUpper", "mouthSmileLeft", "mouthSmileRight", "mouthStretchLeft", "mouthStretchRight", "mouthUpperUpLeft", "mouthUpperUpRight", "noseSneerLeft", "noseSneerRight"]
USED = [i for i, n in enumerate(NAMES) if i and "Look" not in n]  # Where the eyes point is measured on its own.

photo, video, layers = np.load(sys.argv[1]), np.load(sys.argv[2]), np.load(__file__.replace("retrain.py", "photo_layer.npz"))  # The last one learned from photos alone.
assert np.bincount(photo["y"]).argmax() == 1, "Most of these photos are happy, so the labels are in another order. See features.py."
sp, sh = photo["plus"].std(), photo["hse"].std()
deep = lambda a, b: np.concatenate([a / sp, b / sh], -1).astype(np.float32)
P, T, V = deep(photo["plus"], photo["hse"]), deep(photo["plus_t"], photo["hse_t"]), deep(video["plus"], video["hse"])
py, ty, vy, who = photo["y"], photo["y_t"], video["y"], video["who"]
found = photo["moves"][:, 0] >= 0; pm, tm, vm = photo["moves"][:, USED], photo["moves_t"][:, USED], video["moves"][..., USED]
calm, calm_moves = P[py == 0].mean(0), pm[found & (py == 0)].mean(0)
own, own_moves, test = np.zeros((len(vy), 1, P.shape[1]), np.float32), np.zeros((len(vy), 1, len(USED)), np.float32), np.ones(len(vy), bool)
for w in set(who):
    rest = np.where((who == w) & (vy == 0))[0][:2]; own[who == w] = V[rest].mean((0, 1)); own_moves[who == w] = vm[rest].mean((0, 1)); test[rest] = False
old = np.concatenate([layers["face_w"] * sp, layers["face2_w"] * sh]); old_calm = calm @ old + layers["face_b"] + layers["face2_b"]

rng = np.random.default_rng(0); some = np.concatenate([(P - calm)[rng.choice(len(P), 5000, False)], (V - own)[:, 2]])
axes = np.linalg.svd(some - some.mean(0), full_matrices=False)[2][:384].T  # Fewer numbers, so it trains in seconds.
Pa, Va = np.hstack([(P - calm)[found] @ axes, pm[found] - calm_moves]), np.concatenate([(V - own) @ axes, vm - own_moves], -1)

def fit(clips):
    """Weights for the deep numbers, weights for the movements, and the scores of a resting face."""
    X, y = np.concatenate([Pa, Va[clips].reshape(-1, Va.shape[-1])]), np.r_[py[found], np.repeat(vy[clips], 5)]
    s = X.std(0) + 1e-3; s[384:] = np.maximum(s[384:], 0.03) / MOVES_COUNT; w = []
    for part, kinds in ((py[found], 7), (np.repeat(vy[clips], 5), 6)): w.append(1 / np.bincount(part, minlength=7)[part] / kinds)  # Rare ones count as much.
    w = np.concatenate(w); c = LogisticRegression(C=0.003, max_iter=150).fit(X / s, y, sample_weight=w * len(w) / w.sum())
    q, k = (c.coef_ / s).T, 1 / (1 + 0.6 * OLD); return k * (axes @ q[:384] + OLD * old), k * q[384:], k * (c.intercept_ + OLD * old_calm)

def shares(z): e = np.exp(z - z.max(-1, keepdims=True)); return e / e.sum(-1, keepdims=True)
def show(name, y, p):
    g = p.argmax(1); q = np.stack([p[:, STATE == k].sum(1) for k in range(4)], 1).argmax(1); print(f"{name}: expressions {np.mean(g == y):.3f}, states {np.mean(q == STATE[y]):.3f}",
        "calm, upbeat, tense, low", np.diag(confusion_matrix(STATE[y], q, normalize="true")).round(2), "each", {int(k): round(float(np.mean(g[y == k] == k)), 2) for k in sorted(set(y))})
z = np.zeros((*V.shape[:2], 7))
for a, b in GroupKFold(3).split(V, vy, who):
    W, M, r = fit(a[test[a]]); z[b] = (V[b] - calm) @ W + (vm[b] - calm_moves) @ M + r - TRUST * ((own[b] - calm) @ W + (own_moves[b] - calm_moves) @ M)
z += LEAN
show("video, new people, one frame", vy[test], shares(z[test][:, 2])); show("video, new people, three frames", vy[test], np.average(shares(z[test][:, 1:4]), axis=1, weights=[0.2, 0.3, 0.5]))
W, M, r = fit(np.where(test)[0]); r = r + LEAN; seen = photo["moves_t"][:, 0] >= 0; show("new photos, no resting face", ty[seen], shares(((T - calm) @ W + (tm - calm_moves) @ M + r)[seen]))

for name, w, b in (("face", W[:photo["plus"].shape[1]] / sp, r - calm @ W - calm_moves @ M), ("face2", W[photo["plus"].shape[1]:] / sh, np.zeros(7))):
    model = onnx.load(f"{sys.argv[3]}/{name}.onnx")
    for i in model.graph.initializer:
        if i.name == "last_w": i.CopyFrom(numpy_helper.from_array(w.astype(np.float32), "last_w"))
        if i.name == "last_b": i.CopyFrom(numpy_helper.from_array(b.astype(np.float32), "last_b"))
    onnx.save(model, f"{sys.argv[4]}/{name}.onnx")
json.dump({"names": [NAMES[i] for i in USED], "weights": M.T.round(4).tolist(), "resting": r.round(4).tolist()}, open(f"{sys.argv[4]}/face.json", "w"), separators=(",", ":"))
