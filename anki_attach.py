"""Attach generated media to Anki notes; shared by audio/ and illustrations/."""

import base64
import json
import os

from random_idiom import anki


def attach(field, todo, value, limit=None):
    """Fill `field` of each note in todo with value(note_id), recording progress in data/attached.json.

    Adds the field and {{field}} at the bottom of each card back to every note type involved if
    missing, and skips notes that no longer exist in Anki.
    """
    path = "data/attached.json"
    attached = set(json.load(open(path))) if os.path.exists(path) else set()
    todo = [n for n in todo if n not in attached][:limit]
    if not todo:
        return print("Nothing new to attach.")
    notes = dict(zip(todo, anki("notesInfo", notes=[int(n) for n in todo])))
    for model in {i["modelName"]: i for i in notes.values() if i}.values():
        if field not in model["fields"]:
            anki("modelFieldAdd", modelName=model["modelName"], fieldName=field, index=len(model["fields"]))
        backs = {name: {"Back": t["Back"] + f"<br>{{{{{field}}}}}"}
                 for name, t in anki("modelTemplates", modelName=model["modelName"]).items()
                 if f"{{{{{field}}}}}" not in t["Back"]}
        if backs:
            anki("updateModelTemplates", model={"name": model["modelName"], "templates": backs})
    for n, note_id in enumerate(todo, 1):
        if not notes[note_id]:
            print(f"{n}/{len(todo)} {note_id} not in Anki, skipped", flush=True)
            continue
        anki("updateNoteFields", note={"id": int(note_id), "fields": {field: value(note_id)}})
        attached.add(note_id)
        os.makedirs("data", exist_ok=True)
        with open(path, "w") as f:
            json.dump(sorted(attached), f, indent=0)
        print(f"{n}/{len(todo)} {note_id}", flush=True)


def store(name, path):
    with open(path, "rb") as f:
        anki("storeMediaFile", filename=name, data=base64.b64encode(f.read()).decode())

