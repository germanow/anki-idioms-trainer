#!/usr/bin/env python3
"""Step 2: put the examples from data/examples.json into Anki's "Another example" field via AnkiConnect.

Adds the field if missing. Card templates and all other fields are never changed, so the examples stay
invisible until you add the field to a template. Records what it wrote in data/attached.json, so rerunning
only sends new or changed examples. Examples you edit in Anki are left alone, and an example is removed if
its definition was edited since. Back up the collection first.
"""
import argparse
import html
import json
import os
import sys

os.chdir(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, "..")
from random_idiom import anki, plain  # noqa: E402

FIELD, PATH = "Another example", "data/attached.json"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("-n", "--count", type=int, help="stop after this many notes")
    limit = parser.parse_args().count
    examples = json.load(open("data/examples.json"))
    attached = json.load(open(PATH)) if os.path.exists(PATH) else {}
    ids, todo = list(examples), []
    for at in range(0, len(ids), 500):
        for i, note in zip(ids[at:at + 500], anki("notesInfo", notes=[int(i) for i in ids[at:at + 500]])):
            if not note:
                continue  # deleted in Anki
            fields = {name: field["value"] for name, field in note["fields"].items()}
            current = fields.get(FIELD, "")
            same = plain(fields["Definition"]) == examples[i]["definition"]
            wanted = html.escape(examples[i].get("example", ""), quote=False) if same else ""
            # Anything in the field that this script didn't write is a hand edit.
            if current != wanted and current in ("", attached.get(i)):
                todo.append((i, wanted, note["modelName"]))
    todo = todo[:limit]
    if not todo:
        return print("Nothing new to attach.")
    for model in {model for _, _, model in todo}:
        if FIELD not in (fields := anki("modelFieldNames", modelName=model)):
            anki("modelFieldAdd", modelName=model, fieldName=FIELD, index=len(fields))
    for n, (i, wanted, _) in enumerate(todo, 1):
        anki("updateNoteFields", note={"id": int(i), "fields": {FIELD: wanted}})
        attached[i] = wanted
        with open(PATH + ".tmp", "w") as f:
            json.dump(attached, f, ensure_ascii=False, indent=0)
        os.replace(PATH + ".tmp", PATH)
        print(f"{n}/{len(todo)} {examples[i]['phrase']}: {wanted or '(removed)'}", flush=True)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("Stopped; rerun to resume.")
