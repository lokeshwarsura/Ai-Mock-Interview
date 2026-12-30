"""Turns recordings into the speech model's numbers, exactly as frontend/src/lib/tone.js does for the microphone.

python listen.py <voice.onnx> <text file with one .wav path a line> <out.npz>
A recording of a few seconds gives one row, from its loudest 3 seconds. A long one gives a row for every 3 seconds in which its owner is talking.
File names must be CREMA-D's or RAVDESS's for train.py to read the person and the emotion from them. Long recordings count as ordinary speech, one person a file.
"""
import re, sys, wave
from multiprocessing import Pool
import numpy as np, onnxruntime as ort

RATE, SIZE, LONG = 16000, 48000, 60 * 16000
hz = lambda mel: np.where(mel < 15, mel * 200 / 3, 1000 * np.exp((mel - 15) * np.log(6.4) / 27))
edges, bins = hz(np.linspace(0, 15 + np.log(8) * 27 / np.log(6.4), 82)), np.linspace(0, RATE / 2, 201)
rise = (bins[None] - edges[:-2, None]) / (edges[1:-1] - edges[:-2])[:, None]
fall = (edges[2:, None] - bins[None]) / (edges[2:] - edges[1:-1])[:, None]
BANK = np.maximum(0, np.minimum(rise, fall)) * (2 / (edges[2:] - edges[:-2]))[:, None]
WINDOW = np.hanning(401)[:-1]

def log_mel(x):
    frames = np.lib.stride_tricks.sliding_window_view(np.pad(x, 200, mode="reflect"), 400)[::160][:300]
    level = np.log10(np.maximum(np.abs(np.fft.rfft(frames * WINDOW)) ** 2 @ BANK.T, 1e-10))
    return ((np.maximum(level, level.max() - 8) + 4) / 4).T.astype(np.float32)

def read(path):
    with wave.open(path) as w:
        x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
        x, step = x.reshape(-1, w.getnchannels()).mean(1), w.getframerate() // RATE
    return x[:len(x) // step * step].reshape(-1, step).mean(1).astype(np.float32)

def pieces(x):
    if len(x) < LONG:
        if len(x) > SIZE:
            total = np.cumsum(np.r_[0, x ** 2]); start = int(np.argmax(total[SIZE:] - total[:-SIZE])); x = x[start:start + SIZE]
        return [x]
    level = lambda s: np.sqrt((s[:len(s) // 320 * 320].reshape(-1, 320) ** 2).mean(1) + 1e-12)
    own = np.quantile(level(x), 0.97)  # Someone else in the room is heard too, but not as loud.
    windows = [x[i:i + SIZE] for i in range(0, len(x) - SIZE + 1, SIZE)]
    return [w for w in windows if np.quantile(level(w), 0.95) >= 0.35 * own and (level(w) > 0.2 * own).mean() >= 0.4]

def load(model):
    global session
    options = ort.SessionOptions(); options.intra_op_num_threads = 1; session = ort.InferenceSession(model, options)

def numbers(x):
    level = np.array([np.sqrt(np.mean(x[i:i + 320] ** 2) + 1e-12) for i in range(0, len(x) - 320, 320)])[:150]
    spoken = np.zeros(150, bool); spoken[:len(level)] = level > 0.15 * np.quantile(level, 0.95)
    rows = session.run(None, {"input_features": log_mel(np.pad(x, (0, SIZE - len(x))))[None]})[0][0][spoken]
    return np.r_[rows.mean(0), rows.std(0)].astype(np.float16)

def one(path):
    try: return [numbers(x) for x in pieces(read(path))]
    except Exception: return []  # An empty or damaged file.

if __name__ == "__main__":
    paths = open(sys.argv[2], encoding="utf-8").read().split()
    with Pool(6, load, (sys.argv[1],)) as pool: found = [(p, v) for p, rows in zip(paths, pool.map(one, paths, chunksize=max(1, min(16, len(paths) // 24)))) for v in rows]
    np.savez(sys.argv[3], F=np.stack([v for _, v in found]), P=np.array([p for p, _ in found])); print(len(found), "rows from", len({p for p, _ in found}), "of", len(paths), "recordings")
