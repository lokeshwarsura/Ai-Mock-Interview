"""Fits the weights in frontend/src/lib/gaze.js on photos of people who looked at known points on their own laptops.

The photos are from MPIIFaceGaze (CC BY-NC-SA 4.0): 15 people, of whom this takes the 16 fullest sittings each. In an empty folder:
1. uv run --no-project --with numpy,scipy python eyes.py get    fetches eyes/*.jpg, and writes where they looked to truth.json
2. start serve.py there and open eyes.html, which writes eyes.json
3. uv run --no-project --with numpy,scipy python eyes.py fit    prints the weights, and writes folds.json
4. node eyes.mjs <folder>    how often the site is right
"""
import collections
import io
import json
import re
import sys
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

PHOTOS = "https://datasets.d2.mpi-inf.mpg.de/MPIIGaze/MPIIFaceGaze.zip"
SITTING, SITTINGS = 20, 16  # photos taken in one go, and how many of those for each person
FOLDS = 5
EYES = [(468, 33, 133, 159, 145), (473, 362, 263, 386, 374)]  # As in gaze.js: the iris, both corners and both lids.


class Remote(io.RawIOBase):
    """A file on a server, of which only the parts that are read are fetched."""

    def __init__(self, url):
        self.url, self.at = url, 0
        self.size = int(urllib.request.urlopen(urllib.request.Request(url, method="HEAD"), timeout=60).headers["Content-Length"])

    def seekable(self):
        return True

    def readable(self):
        return True

    def tell(self):
        return self.at

    def seek(self, offset, whence=0):
        self.at = [0, self.at, self.size][whence] + offset
        return self.at

    def readinto(self, buffer):
        if self.at >= self.size:
            return 0
        asked = {"Range": f"bytes={self.at}-{min(self.size, self.at + len(buffer)) - 1}"}
        data = urllib.request.urlopen(urllib.request.Request(self.url, headers=asked), timeout=60).read()
        buffer[: len(data)] = data
        self.at += len(data)
        return len(data)


def get() -> None:
    from scipy.io import loadmat

    archive = lambda: zipfile.ZipFile(io.BufferedReader(Remote(PHOTOS), 1 << 20))
    with archive() as files:
        sittings, truth = collections.defaultdict(lambda: collections.defaultdict(list)), []
        for name in files.namelist():
            if found := re.search(r"(p\d+)/(day\d+)/(\d+)\.jpg$", name):
                sittings[found[1]][found[2], (int(found[3]) - 1) // SITTING].append(name)
        chosen = {p: sorted(groups.items(), key=lambda g: -len(g[1]))[:SITTINGS] for p, groups in sittings.items()}
        for person, groups in chosen.items():
            folder = groups[0][1][0].split("/day")[0]
            size = loadmat(io.BytesIO(files.read(f"{folder}/Calibration/screenSize.mat")))
            wide, high, *cm = (float(size[k].squeeze()) for k in ("width_pixel", "height_pixel", "width_mm", "height_mm"))
            lines = {line.split()[0]: np.array(line.split()[1:-1], float) for line in files.read(f"{folder}/{person}.txt").decode().splitlines()}
            for number, (_, names) in enumerate(groups):
                for name in names:
                    if (line := lines.get("/".join(name.split("/")[-2:]))) is not None:
                        face, target = line[20:23] / 10, line[23:26] / 10  # centimetres from the camera
                        truth.append({"photo": f"{person}_{number:02d}_{name.split('/')[-2]}_{name.split('/')[-1]}", "from": name, "person": person, "sitting": f"{person}_{number}",
                                      "x": line[0] / wide, "y": line[1] / high, "width": cm[0] / 10, "height": cm[1] / 10, "distance": face[2], "to": (target - face).tolist()})
    Path("eyes").mkdir()
    Path("truth.json").write_text(json.dumps(truth))

    def save(part):
        with archive() as files:
            for t in part:
                Path("eyes", t["photo"]).write_bytes(files.read(t["from"]))

    with ThreadPoolExecutor(8) as pool:
        list(pool.map(save, [truth[i::8] for i in range(8)]))
    print(len(truth), "photos of", len(chosen), "people")


def features(photo: dict) -> tuple[list, list]:
    """What gaze.js looks at: the head and the eyes, sideways and up."""
    m, s, degrees = np.array(photo["matrix"]), photo["movements"], np.degrees
    side, up = degrees(np.arctan2(m[8], m[10])), degrees(np.arctan2(m[9], np.hypot(m[8], m[10])))
    turn = (s["eyeLookOutLeft"] - s["eyeLookInLeft"] + s["eyeLookInRight"] - s["eyeLookOutRight"]) / 2
    raised = (s["eyeLookUpLeft"] + s["eyeLookUpRight"] - s["eyeLookDownLeft"] - s["eyeLookDownRight"]) / 2
    at = lambda i: np.array([photo["points"][str(i)][axis] for axis in "xyz"]) * [photo["aspect"], 1, photo["aspect"]]
    lift, opened = [], []
    for iris, left, right, top, bottom in EYES:
        width = np.linalg.norm(at(left) - at(right))
        lift.append(((at(left) + at(right))[1] / 2 - at(iris)[1]) / width)
        opened.append(np.linalg.norm(at(top) - at(bottom)) / width)
    return [side, turn], [up, raised, np.mean(lift), np.mean(opened)]


def fit() -> None:
    truth, seen = json.loads(Path("truth.json").read_text()), json.loads(Path("eyes.json").read_text())
    truth = [t for t in truth if t["photo"] in seen]
    people, sitting = np.array([t["person"] for t in truth]), np.unique([t["sitting"] for t in truth], return_inverse=True)[1]
    to = np.array([t["to"] for t in truth])
    angles = {"side": np.degrees(np.arctan2(to[:, 0], -to[:, 2])), "up": np.degrees(np.arctan2(-to[:, 1], np.hypot(to[:, 0], to[:, 2])))}
    inputs = dict(zip(angles, map(np.array, zip(*(features(seen[t["photo"]]) for t in truth)))))
    # Within a sitting, the camera and the way someone sits stay the same, so only the differences count.
    centred = lambda v: v - (np.array([np.bincount(sitting, c) for c in np.atleast_2d(v.T)]).T / np.bincount(sitting)[:, None])[sitting].reshape(v.shape)
    names = sorted(set(people))

    def solve(use):
        found = {}
        for way, angle in angles.items():
            weights = np.linalg.lstsq(centred(inputs[way])[use], centred(angle)[use], rcond=None)[0]
            rest = inputs[way] @ weights - angle
            level = np.median([np.median(rest[use & (people == p)]) for p in set(people[use])])
            found[way] = {"weights": weights.round(3).tolist(), "level": round(float(level), 1)}
        return found

    print(len(truth), "photos\nsideways: head, eyes; up: head, eyes, iris, lids:", solve(np.ones(len(truth), bool)))
    folds = [{"people": names[i::FOLDS], **solve(~np.isin(people, names[i::FOLDS]))} for i in range(FOLDS)]
    Path("folds.json").write_text(json.dumps(folds))


if __name__ == "__main__":
    {"get": get, "fit": fit}[sys.argv[1]]()
