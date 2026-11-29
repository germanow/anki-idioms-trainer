#!/usr/bin/env python3
"""Step 2: attach clips/<note_id>_phrase.mp3 and _example.mp3 to Anki notes via AnkiConnect.

Attaches whatever clips exist now and records each note in data/attached.json, so rerunning only
attaches new ones. Adds an "Audio" field to the note type and {{Audio}} to the bottom of the back of
each card template if missing; Anki autoplays the clips on reveal. Back up the collection first.
"""

import argparse
import json
import os
import sys

os.chdir(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, "..")
from anki_attach import attach, store  # noqa: E402


def sounds(note_id):
    for kind in ("phrase", "example"):
        store(f"idiom_{note_id}_{kind}.mp3", f"clips/{note_id}_{kind}.mp3")
    return f"[sound:idiom_{note_id}_phrase.mp3][sound:idiom_{note_id}_example.mp3]"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-n", "--count", type=int, help="stop after attaching this many notes")
    limit = parser.parse_args().count
    order = [str(i["note_id"]) for i in json.load(open("../idioms.json"))]
    attach("Audio", [n for n in order if os.path.exists(f"clips/{n}_example.mp3")], sounds, limit)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("Stopped; rerun to resume.")
