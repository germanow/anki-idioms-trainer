#!/usr/bin/env python3
"""Step 4: attach shrunk small/<note_id>.jpg to Anki notes via AnkiConnect.

Attaches whatever images exist now and records each note in data/attached.json, so rerunning only
attaches new images. Adds an "Image" field to the note type and {{Image}} to the back of each
card template if missing. Back up the collection first.
"""

import argparse
import json
import os
import sys

os.chdir(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, "..")
from anki_attach import attach, store  # noqa: E402


def image(note_id):
    store(f"idiom_{note_id}.jpg", f"small/{note_id}.jpg")
    return f'<img src="idiom_{note_id}.jpg">'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-n", "--count", type=int, help="stop after attaching this many images")
    limit = parser.parse_args().count
    order = [str(i["note_id"]) for i in json.load(open("../idioms.json"))]
    attach("Image", [n for n in order if os.path.exists(f"small/{n}.jpg")], image, limit)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("Stopped; rerun to resume.")
