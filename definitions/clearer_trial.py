#!/usr/bin/env python3
"""Trial: "only shorter" (trial.py's prompt) against "shorter and clearer" on the same 20 idioms.

Writes data/clearer.json. Env: OLLAMA_URL.
"""
import json,random,re,time
from trial import SYSTEM,call,problems
CLEAR="""You write definitions for English idioms on a learner's flashcards.
You get an idiom, its current definition and an example sentence. Write a definition that a learner understands at once.

Rules:
- Start directly with the meaning. Never open with "this idiom means", "used when", "a way of saying", "if you", "when someone" or similar.
- If the current definition is vague or incomplete, make it clearer and more specific, using the example and the well-established meaning of the idiom. If it is already clear, only tighten it.
- Never contradict the current definition, drop one of its senses, or add anything you are not sure is standard usage. Do not copy details that belong only to the example sentence.
- Match the idiom's grammar: verb idioms start with "to ...", descriptions are an adjective or adverb phrase, things are a noun phrase, whole-sentence sayings state the message or advice directly, never as "to ...".
- Do not repeat the idiom. You may reuse a single word from it when the definition needs it.
- Use simple, concrete words. Usually 8-18 words, at most 25, no final period.

Examples:
Idiom: a finger in every pie
Current: If someone has a finger in every pie, they are involved in many activities.
Example: Our VP has a finger in every pie, so nothing moves without his sign-off.
Definition: involvement in, or influence over, lots of different activities, projects or affairs at once

Idiom: bread and butter
Current: This expression refers to the reason for someone to make money.
Definition: a job or activity that provides you with the money you need to live

Idiom: put the clock back
Current: This idiom means to change to a lower level or earlier time.
Definition: to undo progress, or return policies, norms or conditions to how they used to be

Idiom: go through the proper channels
Current: This expression means to follow the correct steps in order to get something done.
Definition: to follow the official process and go to the right people instead of taking shortcuts

Idiom: upset the apple cart
Current: If you upset the apple cart, you do or say something to spoil a satisfactory plan or situation.
Definition: to do or say something that spoils a satisfactory plan or situation

Idiom: actions speak louder than words
Current: This idiom means that what a person does is more important than what they say.
Definition: what people do matters more than what they say

Reply with the definition only."""
M="gemma4:26b"
used={x["phrase"] for x in json.load(open("data/trial3.json"))[M]}|{"tie up loose ends"}|{l[7:] for t in(SYSTEM,CLEAR) for l in t.splitlines() if l.startswith("Idiom: ")}
d=[i for i in json.load(open("../idioms.json")) if i["phrase"] not in used and re.match(r"(this|the|if|when|to say)\b",i["definition"],re.I)]
random.seed(11); S=random.sample(d,10)
S+=random.sample([i for i in d if i not in S and len(i["definition"].split())<=9],10)
def write(i,system,limit,example):
    msgs=[{"role":"system","content":system},{"role":"user","content":f"Idiom: {i['phrase']}\nCurrent: {i['definition']}\n"+(f"Example: {i['example']}\n" if example else "")+"Definition:"}]
    for _ in range(3):
        g=call("/api/chat",{"model":M,"stream":False,"think":False,"options":{"temperature":0},"messages":msgs})["message"]["content"].strip().strip('"“”').rstrip(".")
        bad=problems(i["phrase"],g,limit)
        if not bad: break
        msgs+=[{"role":"assistant","content":g},{"role":"user","content":"Rejected: "+"; ".join(bad)+". Write a corrected definition only."}]
    return g,bad
t=time.time(); out=[]
for n,i in enumerate(S):
    a,ab=write(i,SYSTEM,20,False); b,bb=write(i,CLEAR,25,True)
    out.append(dict(note_id=i["note_id"],phrase=i["phrase"],group="random" if n<10 else "vague",old=i["definition"],example=i["example"],shorter=a,clearer=b,bad=[ab,bb]))
    print(f"\n# {i['phrase']} [{out[-1]['group']}]\n  old: {i['definition']}\n  ex: {i['example']}\n  shorter: {a} {ab or ''}\n  clearer: {b} {bb or ''}",flush=True)
json.dump(out,open("data/clearer.json","w"),ensure_ascii=False,indent=1)
w=lambda k:sum(len(x[k].split()) for x in out)/len(out)
print(f"\nwords: old {w('old'):.1f}, shorter {w('shorter'):.1f}, clearer {w('clearer'):.1f}; {time.time()-t:.0f}s")
