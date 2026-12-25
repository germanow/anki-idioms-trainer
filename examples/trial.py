#!/usr/bin/env python3
"""Trial: do fixed or rewritten example sentences beat the originals? 40 random idioms, saved to data/trial.json.

Guess test: with the idiom blanked out, a model picks its meaning from 10 glosses, in 3 shuffles.
Head-to-head: a judge compares two versions in both orders; a win counts only if both orders agree.
data/blind.txt holds the versions in shuffled order for reading without knowing which is which.
Usage: trial.py write|guess|judge, in that order; each step saves. Env: OLLAMA_URL.
"""
import json
import os
import random
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor

os.chdir(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, "../definitions")
from gen_glosses import call, unload

WRITER, GUESSER, JUDGE = "gemma4:26b", "qwen3.5:9b", "qwen3.8"
OUT, KINDS = "data/trial.json", ("original", "fix", "rewrite")
FIX = """You proofread example sentences on an English learner's idiom flashcards.
Correct only real mistakes: typos, grammar, wrong names ("Marry" for "Mary"), unnatural wording, or an idiom used in the wrong form or sense.
Change as little as possible. If nothing is wrong, return the example exactly as it is. Reply with the example only."""
REWRITE = """You write example sentences for an English learner's idiom flashcards.
You get an idiom, its meaning and the current example. Write a better example.

Rules:
- The situation must let a reader who has never met the idiom work out its meaning. Show it through concrete events, causes or results.
- Never state or paraphrase the meaning next to the idiom ("he was broke and on his uppers").
- Use the idiom in the sense given, in a form native speakers really use, with natural tense and word order.
- Sound like something a person would really say or write, not a textbook.
- One or two sentences, at most 25 words in total.

Example:
Idiom: a damp squib
Meaning: something much less exciting than expected
Current: The party was a damp squib.
Better: They'd advertised the fireworks for weeks, but it was a damp squib: three rockets and everyone home by nine.

Reply with the example only."""
BLANK = """Copy the text exactly, but replace the idiom, in whatever form it appears, with [...]. Change nothing else. If it appears twice, replace both. Reply with the text only."""


def chat(model, user, system=None, schema=None):
    messages = ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": user}]
    body = {"model": model, "stream": False, "think": False, "options": {"temperature": 0, "num_ctx": 2048}, "messages": messages}
    reply = call("/api/chat", body | ({"format": schema} if schema else {}))
    return reply["message"]["content"].strip()


def choose(model, prompt, options):
    schema = {"type": "object", "properties": {"answer": {"type": "string", "enum": options}}, "required": ["answer"]}
    return json.loads(chat(model, prompt, schema=schema))["answer"]


def blanked(phrase, text):
    """The text with the idiom blanked, or None when the model changed anything else."""
    out = chat(WRITER, f"Idiom: {phrase}\nText: {text}", BLANK)
    pattern = ".+?".join(re.escape(part) for part in out.split("[...]"))
    return out if "[...]" in out and re.fullmatch(pattern, text, re.S) else None


def each(step, rows, model):
    """Run step on every row, four at a time, then free the GPU and save."""
    start = time.time()
    with ThreadPoolExecutor(4) as pool:
        for n, _ in enumerate(pool.map(step, rows), 1):
            print(f"{step.__name__} {n}/{len(rows)} ({time.time() - start:.0f}s)", flush=True)
    unload(model)
    json.dump(rows, open(OUT, "w"), ensure_ascii=False, indent=1)


def write(row):
    prompt = f"Idiom: {row['phrase']}\nMeaning: {row['gloss']}\nCurrent: {row['text']['original']}\n"
    row["text"]["fix"] = chat(WRITER, prompt + "Corrected:", FIX)
    row["text"]["rewrite"] = chat(WRITER, prompt + "Better:", REWRITE)
    row["blank"] = {k: blanked(row["phrase"], t) for k, t in row["text"].items()}


def guess(row):
    row["guess"] = {}
    for kind, blank in row["blank"].items():
        hits = 0
        for seed in range(3):
            options = [row["gloss"], *row["distractors"]]
            random.Random(seed).shuffle(options)
            listed = "\n".join(f"{k}. {o}" for k, o in enumerate(options))
            answer = blank and choose(GUESSER, f"An idiom has been replaced by [...] in this text:\n{blank}\n\n"
                                      f"Which meaning does the missing idiom have?\n{listed}", [str(k) for k in range(10)])
            hits += bool(answer) and options[int(answer)] == row["gloss"]
        row["guess"][kind] = hits if blank else None


ASK = {"english": "Which example is more correct, natural English and uses the idiom the way native speakers do?",
       "helps": "Which example better helps a learner understand and remember what the idiom means?"}


def judge(row):
    row["judge"] = {}
    for a, b in (("original", "fix"), ("original", "rewrite"), ("fix", "rewrite")):
        for name, question in ASK.items():
            votes = []
            for one, two in ((a, b), (b, a)):
                if row["text"][a] == row["text"][b]:
                    votes.append("same")
                    continue
                pick = choose(JUDGE, f"Idiom: {row['phrase']}\nMeaning: {row['gloss']}\n\n1. {row['text'][one]}\n"
                              f"2. {row['text'][two]}\n\n{question} Answer 1, 2 or equal.", ["1", "2", "equal"])
                votes.append({"1": one, "2": two, "equal": "equal"}[pick])
            row["judge"][f"{a}/{b} {name}"] = votes[0] if votes[0] == votes[1] else "split"


def sample():
    glosses = json.load(open("../definitions/data/glosses.json"))
    meaning = lambda i: glosses.get(str(i["note_id"]), {}).get("gloss") or i["definition"]
    idioms = [i for i in json.load(open("../idioms.json")) if i["phrase"] != "a damp squib"]
    rng = random.Random(7)
    for idiom in rng.sample(idioms, 40):
        gloss = meaning(idiom)
        # Distractors share the gloss's grammar, so form alone doesn't give the answer away.
        same = [m for m in map(meaning, idioms) if m != gloss and m.startswith("to ") == gloss.startswith("to ")]
        yield {"note_id": idiom["note_id"], "phrase": idiom["phrase"], "gloss": gloss,
               "text": {"original": idiom["example"]}, "distractors": rng.sample(same, 9)}


def main():
    step = {"write": write, "guess": guess, "judge": judge}[sys.argv[1]]
    rows = list(sample()) if step is write else json.load(open(OUT))
    each(step, rows, {write: WRITER, guess: GUESSER, judge: JUDGE}[step])
    if step is write:
        with open("data/blind.txt", "w") as f:
            for n, row in enumerate(rows):
                order = random.Random(f"blind{n}").sample(KINDS, 3)
                f.write(f"{n}. {row['phrase']} = {row['gloss']}\n"
                        + "".join(f"  {x}: {row['text'][k]}\n" for x, k in zip("ABC", order)))


if __name__ == "__main__":
    main()
