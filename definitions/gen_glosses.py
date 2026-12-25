#!/usr/bin/env python3
"""Step 1: write a short, clear gloss for each idiom in ../idioms.json, using Ollama.

Gemma writes, code checks the form, and a decision model checks the meaning; rejected glosses are
rewritten up to twice. Definitions that are already good are left alone. Saves data/glosses.json
({note_id: {phrase, definition, status, gloss}}) as it goes; rerun to resume. Statuses: draft
(not checked yet), pass, keep (original is fine), fail (no good gloss, the card keeps its definition),
manual (written by hand after a fail).
Env: OLLAMA_URL (default http://192.168.0.31:11434).
"""
import argparse
import json
import os
import re
import time
import urllib.request

URL = os.environ.get("OLLAMA_URL", "http://192.168.0.31:11434")
WRITER, CHECKER = "gemma4:26b", "nimble"
ROUNDS, CHUNK, WORDS = 3, 400, 16
OUT = "data/glosses.json"
SYSTEM = """You write short, clear definitions for English idioms on a learner's flashcards.
You get an idiom, its current definition and an example sentence.

First decide whether the current definition already tells a learner what the idiom means.
- If it does, only tighten it: remove the wordy framing and keep the meaning, adding nothing. One word is enough if it says everything.
- If it is vague, wrong or misses the point, write what the idiom really means in standard English, as briefly as possible. Use the example to see which sense is meant.

Rules:
- Start directly with the meaning. Never open with "this idiom means", "used when", "a way of saying", "if you", "when someone" or similar.
- Every word must earn its place. Never pad with near-synonyms ("scold, criticize or punish") or restate the same idea ("alone, without anyone else").
- Keep every distinct sense and important condition of the current definition. Do not add details you are not sure about or that belong only to the example sentence.
- Match the idiom's grammar: verb idioms start with "to ...", descriptions are an adjective or adverb phrase, things are a noun phrase, whole-sentence sayings state the message or advice directly, never as "to ...".
- Do not repeat the idiom. You may reuse a single word from it when the definition needs it.
- Use simple, concrete words. At most 16 words, no final period.

Examples:
Idiom: at the drop of a hat
Current: If you would do something at the drop of a hat, you would do it immediately and without hesitation.
Definition: immediately, without hesitation

Idiom: over the moon
Current: This idiom means very happy.
Definition: very happy

Idiom: bread and butter
Current: This expression refers to the reason for someone to make money.
Definition: a job or activity that provides the money you need to live

Idiom: put the clock back
Current: This idiom means to change to a lower level or earlier time.
Definition: to undo progress and return to how things used to be

Idiom: go through the proper channels
Current: This expression means to follow the correct steps in order to get something done.
Definition: to follow the official process and ask the right people instead of taking shortcuts

Idiom: upset the apple cart
Current: If you upset the apple cart, you do or say something to spoil a satisfactory plan or situation.
Definition: to do or say something that spoils a satisfactory plan or situation

Idiom: actions speak louder than words
Current: This idiom means that what a person does is more important than what they say.
Definition: what people do matters more than what they say

Reply with the definition only."""
STOP=set("own time day life way thing things people person make take good better best like know say see want need put come each every everyone other others before after a an the to of in on at for and or your one one's someone something somebody someone's be is are it its it's as with by from up out you not no do have get go that this my his her their there there's such than don't all what who how will can off over down into if when so but me i we us they them has had was were".split())
stem=lambda x:re.sub(r"(?<=...)('s|ing|ed|es|s|e)$","",x)
words=lambda s:re.findall(r"[a-z][a-z']*",s.lower().replace("’","'"))
LEAD=re.compile(r"(this|the|an?) (\w+ )?(idiom|expression|phrase|saying|term)\b|(this|it) (means|refers to)\b|(means|refers to|used (to|when|for))\b|(a|this is an?) (\w+ )?way of\b|to (say|describe)\b.*\b(that|as)\b|definition:|(if|when)\b",re.I)
# Marks an original definition as wordy, on top of LEAD.
WORDY = re.compile(r".*\b(this (idiom|expression|phrase)|means|is someone)\b|(this|these|people|someone|somebody|something|telling|to (say|describe)|we|you|used|refers|a person|in this|here|it is|although)\b", re.I | re.S)
QUESTIONS = {
    "wrong": {"type": "noul", "instructions": "Is `new` a wrong or misleading definition of `idiom`?", "criteria": {
        "false": "`new` gives the usual meaning of `idiom`",
        "true": "`new` gives a different meaning or includes a detail that is not true of `idiom`"}},
    "contradicts": {"type": "noul", "instructions": "Does `new` conflict with `original`?", "criteria": {
        "false": "`new` agrees with `original`, or explains it more fully",
        "true": "`new` says something incompatible with `original`"}}}


def call(path, body, attempts=10):
    """POST to Ollama, waiting and retrying so a short laptop outage doesn't end the run."""
    request = urllib.request.Request(URL + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
    for attempt in range(1, attempts + 1):
        try:
            return json.load(urllib.request.urlopen(request, timeout=600))
        except OSError as exc:
            if attempt == attempts:
                raise
            print(f"  {exc}; retry {attempt}/{attempts - 1} in 60s", flush=True)
            time.sleep(60)


def problems(phrase, gloss, limit=WORDS):
    if not gloss:
        return ["it is empty"]
    found = []
    if LEAD.match(gloss):
        found.append("it opens with a lead-in instead of the meaning")
    if " ".join(words(phrase)) in " ".join(words(gloss)):
        found.append("it repeats the whole idiom")
    key = {stem(x) for x in words(phrase) if x not in STOP and len(x) > 2}
    repeated = {x for x in words(gloss) if stem(x) in key}
    if repeated and (len({stem(x) for x in repeated}) > 1 or len(key) == 1):
        found.append("it repeats idiom words: " + ", ".join(sorted(repeated)))
    if len(gloss.split()) > limit:
        found.append(f"it has {len(gloss.split())} words, the limit is {limit}")
    if "\n" in gloss:
        found.append("it has more than one line")
    return found


def write(idiom, rejected):
    messages = [{"role": "system", "content": SYSTEM},
                {"role": "user", "content": f"Idiom: {idiom['phrase']}\nCurrent: {idiom['definition']}\n"
                                            f"Example: {idiom['example']}\nDefinition:"}]
    for gloss, reason in rejected:
        messages += [{"role": "assistant", "content": gloss},
                     {"role": "user", "content": f"Rejected: {reason}. Write a corrected definition only."}]
    reply = call("/api/chat", {"model": WRITER, "stream": False, "think": False, "options": {"temperature": 0},
                               "messages": messages})
    return reply["message"]["content"].strip().strip('"“”').rstrip(".")


def misleading(idiom, gloss):
    answers = call("/v1/systemone", {"model": CHECKER, "questions": QUESTIONS, "state": {
        "idiom": idiom["phrase"], "original": idiom["definition"], "new": gloss}})["answers"]
    return max(a["noul"] for a in answers.values()) >= 0.5


def unload(model):
    call("/api/generate", {"model": model, "keep_alive": 0})


def run(idioms):
    """Gloss these idioms, skipping ones already done for the same definition."""
    done = json.load(open(OUT)) if os.path.exists(OUT) else {}

    def save(idiom, status, **extra):
        done[str(idiom["note_id"])] = {"phrase": idiom["phrase"], "definition": idiom["definition"], "status": status, **extra}
        with open(OUT + ".tmp", "w") as f:
            json.dump(done, f, ensure_ascii=False, indent=1)
        os.replace(OUT + ".tmp", OUT)

    todo, drafts = [], {}
    for idiom in idioms:
        old = done.get(str(idiom["note_id"]), {})
        if old.get("definition") == idiom["definition"]:
            if old["status"] != "draft":
                continue
            drafts[idiom["note_id"]] = old
        if not WORDY.match(idiom["definition"]) and not problems(idiom["phrase"], idiom["definition"], 25):
            save(idiom, "keep")
        else:
            todo.append(idiom)
    start, finished = time.time(), 0
    print(f"{len(todo)} to write", flush=True)
    # Work in chunks so the laptop swaps models rarely but checked glosses still arrive regularly.
    for at in range(0, len(todo), CHUNK):
        pending = [(idiom, drafts.get(idiom["note_id"], {}).get("rejected", [])) for idiom in todo[at:at + CHUNK]]
        for _ in range(ROUNDS):
            written = []
            for idiom, rejected in pending:
                old = drafts.pop(idiom["note_id"], None)
                gloss = old["draft"] if old else write(idiom, rejected)
                save(idiom, "draft", draft=gloss, rejected=rejected)
                written.append((idiom, rejected, gloss, "; ".join(problems(idiom["phrase"], gloss))))
                print(f"\r  written {len(written)}/{len(pending)} ({time.time() - start:.0f}s) ", end="", flush=True)
            print()
            unload(WRITER)
            pending = []
            for n, (idiom, rejected, gloss, reason) in enumerate(written, 1):
                if not reason and misleading(idiom, gloss):
                    reason = "it gives a wrong or misleading meaning for this idiom"
                if reason:
                    pending.append((idiom, rejected + [(gloss, reason)]))
                else:
                    save(idiom, "pass", gloss=gloss, **({"rejected": rejected} if rejected else {}))
                print(f"\r  checked {n}/{len(written)} ({time.time() - start:.0f}s) ", end="", flush=True)
            print()
            unload(CHECKER)
            if not pending:
                break
        for idiom, rejected in pending:
            save(idiom, "fail", rejected=rejected)
        finished += len(todo[at:at + CHUNK])
        spent = time.time() - start
        print(f"{finished}/{len(todo)} done, {len(pending)} failed in this chunk, {spent / 60:.0f} min, "
              f"about {spent / finished * (len(todo) - finished) / 60:.0f} min left", flush=True)
    return done


def main():
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("-n", "--count", type=int, help="only look at the first COUNT idioms")
    run(json.load(open("../idioms.json"))[:parser.parse_args().count])


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("Stopped; rerun to resume.")
