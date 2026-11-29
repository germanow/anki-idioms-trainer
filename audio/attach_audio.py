#!/usr/bin/env python3
"""Step 2: attach clips/<note_id>_phrase.mp3 and _example.mp3 to Anki notes via AnkiConnect.

Attaches whatever clips exist now and records each note in data/attached.json, so rerunning only
attaches new ones. Adds an "Audio" field to the note type and {{Audio}} to the bottom of the back of
each card template if missing; Anki autoplays the clips on reveal. Back up the collection first.
"""

import argparse
import base64
import json
import os
import sys

sys.path.insert(0, "..")
from random_idiom import anki  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-n", "--count", type=int, help="stop after attaching this many notes")
    limit = parser.parse_args().count
    os.makedirs("data", exist_ok=True)
    attached = set(json.load(open("data/attached.json"))) if os.path.exists("data/attached.json") else set()
    order = [str(i["note_id"]) for i in json.load(open("../idioms.json"))]
    todo = [n for n in order if n not in attached and os.path.exists(f"clips/{n}_example.mp3")][:limit]
    if not todo:
        return print("Nothing new to attach.")
    note = anki("notesInfo", notes=[int(todo[0])])[0]
    model = note["modelName"]
    if "Audio" not in note["fields"]:
        anki("modelFieldAdd", modelName=model, fieldName="Audio", index=len(note["fields"]))
    templates = anki("modelTemplates", modelName=model)
    backs = {name: {"Back": t["Back"] + "<br>{{Audio}}"} for name, t in templates.items()
             if "{{Audio}}" not in t["Back"]}
    if backs:
        anki("updateModelTemplates", model={"name": model, "templates": backs})
    for n, note_id in enumerate(todo, 1):
        sounds = ""
        for kind in ("phrase", "example"):
            name = f"idiom_{note_id}_{kind}.mp3"
            with open(f"clips/{note_id}_{kind}.mp3", "rb") as f:
                anki("storeMediaFile", filename=name, data=base64.b64encode(f.read()).decode())
            sounds += f"[sound:{name}]"
        anki("updateNoteFields", note={"id": int(note_id), "fields": {"Audio": sounds}})
        attached.add(note_id)
        with open("data/attached.json", "w") as f:
            json.dump(sorted(attached), f, indent=0)
        print(f"{n}/{len(todo)} {note_id}", flush=True)


if __name__ == "__main__":
    main()
