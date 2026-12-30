"""Gets short clips of different people talking to a webcam, together with what viewers thought of them.

They are from the validation part of ChaLearn First Impressions V2 (CC BY-NC 4.0). Only use them to test: the ratings are first
impressions with all their prejudice, and the authors advise against judging people with them.

uv run --no-project --with av,opencv-python-headless,fsspec,aiohttp,pyarrow python tools/ratings/clips.py <empty folder> <how many people>
"""
import csv
import io
import json
import random
import sys
import urllib.parse
import urllib.request
import wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import av
import cv2
import fsspec
import numpy as np
import pyarrow.parquet as parquet

SITE = "https://huggingface.co"
CLIPS = f"{SITE}/datasets/yeray142/first-impressions-v2/resolve/main/"
RATINGS = "lyfesan/chalearn_bigfive_faces"
# In this dataset, "neuroticism" is high for people who seemed at ease.
ASKED = {"extraversion": "friendly", "neuroticism": "at ease", "conscientiousness": "organised", "interview": "invite to an interview"}
RATE, PICTURE_EVERY, MIN_WORDS = 16000, 0.3, 30


def fetch(url: str) -> bytes:
    return urllib.request.urlopen(url, timeout=60).read()


def all_ratings() -> dict[str, dict]:
    files = [f["rfilename"] for f in json.loads(fetch(f"{SITE}/api/datasets/{RATINGS}"))["siblings"] if "validation" in f["rfilename"]]
    found = {}
    for name in files:  # Reads only these columns, because the rest of the file is pictures.
        with fsspec.open(f"{SITE}/datasets/{RATINGS}/resolve/main/{name}", block_size=2**18, cache_type="readahead") as file:
            table = parquet.ParquetFile(file).read(columns=["video_id", *ASKED]).to_pydict()
        for clip, *values in zip(table["video_id"], *(table[key] for key in ASKED)):
            found[clip] = dict(zip(ASKED.values(), values))
    return found


def save(folder: Path, name: str, clip: str) -> None:
    video = fetch(f"{CLIPS}validation/{urllib.parse.quote(clip)}.mp4")
    with av.open(io.BytesIO(video)) as file:
        to_mono = av.AudioResampler("s16", "mono", RATE)
        sound = np.concatenate([part.to_ndarray() for frame in file.decode(audio=0) for part in to_mono.resample(frame)], axis=1)[0]
    with wave.open(str(folder / "sound" / f"{name}.wav"), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(RATE)
        out.writeframes(sound.tobytes())
    with av.open(io.BytesIO(video)) as file:
        kept = 0
        for frame in file.decode(video=0):
            if frame.time >= kept * PICTURE_EVERY:
                picture = frame.to_ndarray(format="bgr24")
                small = cv2.resize(picture, (round(picture.shape[1] * 480 / picture.shape[0]), 480), interpolation=cv2.INTER_AREA)
                cv2.imencode(".jpg", small, [cv2.IMWRITE_JPEG_QUALITY, 90])[1].tofile(folder / "people" / f"{name}_{kept:03d}.jpg")
                kept += 1


def main(folder: str, count: int) -> None:
    folder, ratings, by_video = Path(folder), all_ratings(), {}
    for part in ("people", "sound"):
        (folder / part).mkdir(parents=True)
    for row in csv.DictReader(io.StringIO(fetch(f"{CLIPS}validation/metadata.csv").decode("utf-8"))):
        clip = row["file_name"].removesuffix(".mp4")
        if clip in ratings and len(row["transcription"].split()) >= MIN_WORDS:
            by_video.setdefault(row["video_id"], []).append((clip, row["transcription"]))
    videos = sorted(by_video)
    random.seed(4)
    random.shuffle(videos)
    chosen = {f"{i:03d}": by_video[video][0] for i, video in enumerate(videos[:count])}  # One clip a video, so nobody counts twice.
    with ThreadPoolExecutor(6) as pool:
        list(pool.map(lambda item: save(folder, item[0], item[1][0]), chosen.items()))
    rated = {name: {"ratings": ratings[clip], "words": words} for name, (clip, words) in chosen.items()}
    (folder / "ratings.json").write_text(json.dumps(rated), encoding="utf-8")
    print(f"{len(rated)} people in {folder}")


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]))
