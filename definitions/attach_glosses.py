#!/usr/bin/env python3
"""Step 2: put the glosses from data/glosses.json into Anki's "Gloss" field via AnkiConnect.

Adds the field and makes the card back show Gloss, or Definition when Gloss is empty. Definition is
never changed. Records what it wrote in data/attached.json, so rerunning only sends new or changed
glosses. Glosses you edit in Anki are left alone, and a gloss is removed if its definition was
edited since. Back up the collection first.
"""

import argparse
import html
import json
import os
import sys

os.chdir(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, "..")
from random_idiom import anki, plain  # noqa: E402

PATH = "data/attached.json"
SHOWN = "{{#Gloss}}{{Gloss}}{{/Gloss}}{{^Gloss}}{{Definition}}{{/Gloss}}"


def prepare(model):
    """Add the Gloss field to a note type and show it on the back of its cards, if missing."""
    if "Gloss" not in (fields := anki("modelFieldNames", modelName=model)):
        anki("modelFieldAdd", modelName=model, fieldName="Gloss", index=len(fields))
    backs = {}
    for name, template in anki("modelTemplates", modelName=model).items():
        if "{{Gloss}}" not in template["Back"]:
            if template["Back"].count("{{Definition}}") != 1:
                sys.exit(f'Card "{name}" of "{model}" doesn\'t show {{{{Definition}}}} exactly once; edit it by hand.')
            backs[name] = {"Back": template["Back"].replace("{{Definition}}", SHOWN)}
    if backs:
        anki("updateModelTemplates", model={"name": model, "templates": backs})


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("-n", "--count", type=int, help="stop after this many notes")
    limit = parser.parse_args().count
    glosses = json.load(open("data/glosses.json"))
    attached = json.load(open(PATH)) if os.path.exists(PATH) else {}
    ids, notes = list(glosses), {}
    for at in range(0, len(ids), 500):
        found = anki("notesInfo", notes=[int(i) for i in ids[at:at + 500]])
        notes.update({i: note for i, note in zip(ids[at:at + 500], found) if note})
    todo = []
    for i, note in notes.items():
        fields = {name: field["value"] for name, field in note["fields"].items()}
        current = fields.get("Gloss", "")
        same = plain(fields["Definition"]) == glosses[i]["definition"]
        wanted = html.escape(glosses[i].get("gloss", ""), quote=False) if same else ""
        # Anything in Gloss that this script didn't write is a hand edit.
        if current != wanted and current in ("", attached.get(i)):
            todo.append((i, wanted))
    todo = todo[:limit]
    if not todo:
        return print("Nothing new to attach.")
    for model in {notes[i]["modelName"] for i, _ in todo}:
        prepare(model)
    for n, (i, wanted) in enumerate(todo, 1):
        anki("updateNoteFields", note={"id": int(i), "fields": {"Gloss": wanted}})
        attached[i] = wanted
        with open(PATH + ".tmp", "w") as f:
            json.dump(attached, f, ensure_ascii=False, indent=0)
        os.replace(PATH + ".tmp", PATH)
        print(f"{n}/{len(todo)} {glosses[i]['phrase']}: {wanted or '(removed)'}", flush=True)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("Stopped; rerun to resume.")
