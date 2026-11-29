#!/usr/bin/env python3
"""Step 1: speak each idiom's phrase and example into clips/<note_id>_phrase.mp3 and _example.mp3, using Kokoro.

Goes in idioms.json order and skips notes whose clips already exist; rerun to resume.
Kokoro runs in this process: the model loads at start and is freed when the script exits.
Also rewrites gallery.html with every clip made so far.
"""

import argparse
import html
import json
import logging
import os
import re
import subprocess
import time
import warnings

warnings.filterwarnings("ignore")  # harmless torch/Kokoro deprecation noise
os.environ["HF_HUB_VERBOSITY"] = "error"
logging.getLogger("torch.distributed.elastic.multiprocessing.redirects").setLevel(logging.ERROR)

import numpy as np  # noqa: E402
from kokoro import KPipeline  # noqa: E402

VOICE = "af_heart"
SMALL = {"a", "an", "the", "to", "of", "in", "on", "as"}
FIXED = {  # phrases the rules below get wrong
    "neck and neck / a two horse race": "neck and neck",
    "get a second bite / two bites at the cherry": "get a second bite at the cherry",
    "as strong as a horse / an ox / a lion": "as strong as a horse",
    "lay something on thick / with a trowel": "lay something on thick",
    "fall between / slip through the cracks": "fall between the cracks",
    "kick off smth / kick-start something": "kick off something",
    "yellow-bellied / yellow belly": "yellow-bellied",
    "the old school tie / oldboy network": "the old school tie",
    "lie your way in / out of something": "lie your way into something",
    "done up / dressed up like a dog’s dinner": "done up like a dog’s dinner",
    "wind up / wound up": "wind up",
    "go / be put through the mill": "be put through the mill",
    "Left (s/o) to twist in the wind": "left someone to twist in the wind",
}


def spoken(phrase):
    """Speak only the first of 'a / b' alternatives and drop (notes)."""
    if phrase in FIXED:
        return FIXED[phrase]
    p = re.sub(r"\bs/o\b|\bsmn/smth\b", "someone", phrase)
    p = re.sub(r"\(([^)]*/[^)]*)\)", lambda m: re.split(r"\s*/\s*", m[1])[0], p)
    p = re.sub(r"\s*\([^)]*\)\s*", " ", p).strip()
    left, _, right = p.partition(" / ")
    if len(left.split()) > 1 and set(left.split()) & set(right.split()) - SMALL:
        return left  # whole-phrase alternatives: "bite the dust / hit the dust"
    return re.sub(r"(\s?/\s?\S+)+", "", p)  # one-word swaps: "hold / take the reins"


def speak(pipeline, text, path):
    audio = np.concatenate([r.audio.numpy() for r in pipeline(text, voice=VOICE, speed=1.0)])
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "f32le", "-ar", "24000", "-ac", "1", "-i", "-",
                    "-b:a", "48k", "-f", "mp3", path + ".tmp"], input=audio.astype(np.float32).tobytes(), check=True)
    os.replace(path + ".tmp", path)


def gallery(idioms):
    rows = "".join(
        f"<tr><td>{html.escape(i['phrase'])}<br><audio controls preload=none src='clips/{i['note_id']}_phrase.mp3'>"
        f"</audio></td><td>{html.escape(i['example'])}<br><audio controls preload=none "
        f"src='clips/{i['note_id']}_example.mp3'></audio></td></tr>"
        for i in idioms if os.path.exists(f"clips/{i['note_id']}_example.mp3"))
    with open("gallery.html", "w") as f:
        f.write("<!doctype html><meta charset=utf-8><title>Idiom Audio</title><style>body{font:15px system-ui;"
                "padding:16px}td{border-bottom:1px solid #8884;padding:6px;vertical-align:top}</style>"
                f"<table>{rows}</table>")


def main():
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-n", "--count", type=int, help="stop after this many new notes")
    limit = parser.parse_args().count
    idioms = json.load(open("../idioms.json"))
    os.makedirs("clips", exist_ok=True)
    pipeline = KPipeline(lang_code="a", repo_id="hexgrad/Kokoro-82M")
    done = 0
    start = time.time()
    try:
        for n, idiom in enumerate(idioms, 1):
            if done == limit:
                break
            base = f"clips/{idiom['note_id']}"
            if os.path.exists(f"{base}_example.mp3"):
                continue
            step = time.time()
            speak(pipeline, spoken(idiom["phrase"]), f"{base}_phrase.mp3")
            speak(pipeline, idiom["example"], f"{base}_example.mp3")
            print(f"{n}/{len(idioms)} {base} ({time.time() - step:.1f}s)", flush=True)
            done += 1
    finally:
        print(f"{done} done in {time.time() - start:.0f}s", flush=True)
        gallery(idioms)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("Stopped; rerun to resume.")
