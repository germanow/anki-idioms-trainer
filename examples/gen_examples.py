#!/usr/bin/env python3
"""Step 1: write a second example for each idiom in ../idioms.json, using Ollama. Existing examples are not changed.

Gemma writes, code checks the form, and a decision model rejects examples that use the idiom wrongly; rejected
examples are rewritten up to twice. Saves data/examples.json ({note_id: {phrase, definition, status, example}})
as it goes; rerun to resume. Statuses: draft (not checked yet), pass, fail (the card gets no second example).
Env: OLLAMA_URL (default http://192.168.0.31:11434).
"""
import argparse
import difflib
import json
import os
import sys
import time

os.chdir(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, "../definitions")
from gen_glosses import CHECKER, STOP, WRITER, call, unload, words  # noqa: E402

ROUNDS, CHUNK, WORDS, CUTOFF = 3, 400, 20, 0.2
OUT = "data/examples.json"
SYSTEM = """You write example sentences for an English learner's idiom flashcards.
You get an idiom, its meaning and an example the card already has. Write a second example.

Rules:
- Use a clearly different situation from the existing example.
- The situation must help a reader who has never met the idiom work out its meaning, from concrete events, causes or results.
- The situation must fit every part of the meaning: if it says "by chance", the event happens by chance.
- Do not state the meaning, or a synonym of it, next to the idiom ("he's sharp and there are no flies on him").
- Use the idiom in the form native speakers really use. If several forms are listed, pick one. Quote sayings whole and unchanged.
- Plain everyday English, like something a person would say to a friend or colleague. No dramatic or literary description, and no word used twice without need.
- Aim for 10 to 16 words, never more than 20. One or two sentences on a single line.

Examples:
Idiom: a damp squib
Meaning: something much less exciting than expected
Existing: The party was a damp squib.
Second: They'd advertised the fireworks for weeks, but it was a damp squib: three rockets and home by nine.

Idiom: worm one's way out of something
Meaning: to use devious methods to avoid a responsibility or situation
Existing: You're not going to worm your way out of this project!
Second: He tried to worm his way out of the meeting by inventing a dentist appointment.

Reply with the second example only."""
QUESTION = {"misused": {"type": "noul", "instructions": "Is `idiom` used wrongly in `sentence`?", "criteria": {
    "false": "`sentence` makes sense and uses `idiom` correctly, with the meaning in `meaning`",
    "true": "`sentence` is nonsense or ungrammatical, or the situation doesn't fit `meaning`"}}}


def problems(phrase, text):
    if not text or "\n" in text:
        return "it must be a single line"
    limit = WORDS + max(0, len(phrase.split()) - 5)  # long sayings need room for a context
    if len(text.split()) > limit:
        return f"it has {len(text.split())} words, the limit is {limit}"
    # Close matches, so that irregular forms like "blew" for "blow" count.
    key = [w for w in words(phrase) if w not in STOP]
    if key and not any(difflib.get_close_matches(w, words(text)) for w in key):
        return "it doesn't contain the idiom"
    return ""


def write(row, rejected):
    messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content":
                f"Idiom: {row['phrase']}\nMeaning: {row['gloss']}\nExisting: {row['example']}\nSecond:"}]
    for text, reason in rejected:
        messages += [{"role": "assistant", "content": text},
                     {"role": "user", "content": f"Rejected: {reason}. Write a corrected example only."}]
    reply = call("/api/chat", {"model": WRITER, "stream": False, "think": False, "messages": messages,
                               "options": {"temperature": 0, "num_ctx": 2048}})
    return reply["message"]["content"].strip().removeprefix("Second:").strip()


def misused(row, text):
    state = {"idiom": row["phrase"], "meaning": row["gloss"], "sentence": text}
    answers = call("/v1/systemone", {"model": CHECKER, "questions": QUESTION, "state": state})["answers"]
    return answers["misused"]["noul"] >= CUTOFF


def run(idioms):
    """Write examples for these idioms, skipping ones already done for the same definition."""
    done = json.load(open(OUT)) if os.path.exists(OUT) else {}
    glosses = json.load(open("../definitions/data/glosses.json"))

    def save(row, status, **extra):
        done[str(row["note_id"])] = {"phrase": row["phrase"], "definition": row["definition"], "status": status, **extra}
        with open(OUT + ".tmp", "w") as f:
            json.dump(done, f, ensure_ascii=False, indent=1)
        os.replace(OUT + ".tmp", OUT)

    todo, drafts = [], {}
    for idiom in idioms:
        note_id = str(idiom["note_id"])
        old = done.get(note_id, {})
        if old.get("definition") == idiom["definition"]:
            if old["status"] != "draft":
                continue
            drafts[note_id] = old
        todo.append({**idiom, "gloss": glosses.get(note_id, {}).get("gloss") or idiom["definition"]})
    start, finished = time.time(), 0
    print(f"{len(todo)} to write", flush=True)
    # Work in chunks so the laptop swaps models rarely but checked examples still arrive regularly.
    for at in range(0, len(todo), CHUNK):
        pending = [(row, drafts.get(str(row["note_id"]), {}).get("rejected", [])) for row in todo[at:at + CHUNK]]
        for _ in range(ROUNDS):
            written = []
            for row, rejected in pending:
                old = drafts.pop(str(row["note_id"]), None)
                text = old["draft"] if old else write(row, rejected)
                save(row, "draft", draft=text, rejected=rejected)
                written.append((row, rejected, text))
                print(f"\r  written {len(written)}/{len(pending)} ({time.time() - start:.0f}s) ", end="", flush=True)
            print()
            unload(WRITER)
            pending = []
            for n, (row, rejected, text) in enumerate(written, 1):
                reason = problems(row["phrase"], text)
                if not reason and misused(row, text):
                    reason = "the idiom is used wrongly, or the sentence doesn't make sense or fit the meaning"
                if reason:
                    pending.append((row, rejected + [(text, reason)]))
                else:
                    save(row, "pass", example=text, **({"rejected": rejected} if rejected else {}))
                print(f"\r  checked {n}/{len(written)} ({time.time() - start:.0f}s) ", end="", flush=True)
            print()
            unload(CHECKER)
            if not pending:
                break
        for row, rejected in pending:
            save(row, "fail", rejected=rejected)
        finished += len(todo[at:at + CHUNK])
        spent = time.time() - start
        print(f"{finished}/{len(todo)} done, {len(pending)} failed in this chunk, {spent / 60:.0f} min, "
              f"about {spent / finished * (len(todo) - finished) / 60:.0f} min left", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("-n", "--count", type=int, help="only look at the first COUNT idioms")
    run(json.load(open("../idioms.json"))[:parser.parse_args().count])


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nStopped; rerun to resume.")
