#!/usr/bin/env python3
"""Trial: three gloss styles (shorter, clearer, both) on the 20 idioms in data/clearer.json plus 20 new ones.

Writes data/styles.json. Env: OLLAMA_URL.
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
BOTH="""You write short, clear definitions for English idioms on a learner's flashcards.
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
M="gemma4:26b"
used={x["phrase"] for x in json.load(open("data/trial3.json"))[M]}|{"tie up loose ends"}|{l[7:] for t in(SYSTEM,CLEAR,BOTH) for l in t.splitlines() if l.startswith("Idiom: ")}
d=[i for i in json.load(open("../idioms.json")) if i["phrase"] not in used and re.match(r"(this|the|if|when|to say)\b",i["definition"],re.I)]
first=[x["note_id"] for x in json.load(open("data/clearer.json"))]
S=[i for n in first for i in json.load(open("../idioms.json")) if i["note_id"]==n]
new=[i for i in d if i["note_id"] not in first]
random.seed(23); S+=random.sample(new,10); S+=random.sample([i for i in new if i not in S and len(i["definition"].split())<=9],10)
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
    x=dict(note_id=i["note_id"],phrase=i["phrase"],group="old 20" if n<20 else "new random" if n<30 else "new vague",old=i["definition"],example=i["example"],bad={})
    for k,system,limit,example in(("shorter",SYSTEM,20,False),("clearer",CLEAR,25,True),("both",BOTH,16,True)):
        x[k],bad=write(i,system,limit,example)
        if bad: x["bad"][k]=bad
    out.append(x)
    print(f"\n# {i['phrase']} [{x['group']}]\n  old: {i['definition']}\n  ex: {i['example']}\n  S: {x['shorter']}\n  C: {x['clearer']}\n  B: {x['both']} {x['bad'] or ''}",flush=True)
json.dump(out,open("data/styles.json","w"),ensure_ascii=False,indent=1)
print("\nwords:",{k:round(sum(len(x[k].split()) for x in out)/len(out),1) for k in("old","shorter","clearer","both")},f"{time.time()-t:.0f}s")
