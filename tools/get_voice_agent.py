"""Fetches the optional language model that writes follow-up questions. Free, about 1.2 GB, needs no account.

uv run --no-project python tools/get_voice_agent.py

It goes into the folder .cache/interview-practice in your home folder (or VOICE_AGENT_HOME), outside this project.
To remove it, delete that folder.
"""
import hashlib, io, os, shutil, sys, urllib.request, zipfile
from pathlib import Path

HOME = Path(os.getenv("VOICE_AGENT_HOME") or Path.home() / ".cache" / "interview-practice")
MODEL = ("https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/main/qwen2.5-1.5b-instruct-q4_k_m.gguf",
         "6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e")
PROGRAM = ("https://github.com/ggml-org/llama.cpp/releases/download/b13810/llama-b13810-bin-win-vulkan-x64.zip",
           "7850b6925a12084c97f459ef95c710d979319f3fa1975d5f10f797418b9eb87a")


def fetch(source, target: Path) -> None:
    """Downloads next to the target and only puts it in place when it is exactly the expected file."""
    url, expected = source
    part, seen, done = target.with_suffix(".part"), hashlib.sha256(), 0
    with urllib.request.urlopen(url) as reply, part.open("wb") as out:
        total = int(reply.headers.get("Content-Length") or 0)
        while block := reply.read(1 << 20):
            out.write(block); seen.update(block); done += len(block)
            print(f"\r{target.name}: {done >> 20} of {total >> 20} MB", end="", flush=True)
    print()
    if seen.hexdigest() != expected:
        part.unlink()
        sys.exit(f"{url} is not the expected file, so it was deleted.")
    part.replace(target)


HOME.mkdir(parents=True, exist_ok=True)
if shutil.disk_usage(HOME).free < 2e9:
    sys.exit("This needs about 2 GB of free disk space.")
if not (HOME / "qwen.gguf").exists():
    fetch(MODEL, HOME / "qwen.gguf")
if os.name != "nt":
    if not shutil.which("llama-server"):
        sys.exit("The model is ready. Now install llama.cpp, for example with: brew install llama.cpp")
elif not (HOME / "llama" / "llama-server.exe").exists():
    fetch(PROGRAM, HOME / "llama.zip")
    with zipfile.ZipFile(io.BytesIO((HOME / "llama.zip").read_bytes())) as z:
        z.extractall(HOME / "llama")
    (HOME / "llama.zip").unlink()
print("Ready. Restart the backend to use it.")
