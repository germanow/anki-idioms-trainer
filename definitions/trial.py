#!/usr/bin/env python3
"""Trial: rewrite 30 idiom definitions as short glosses with Ollama and compare them with trial 2.

Writes data/trial3.json. Env: OLLAMA_URL (default http://192.168.0.31:11434).
"""
import json,os,re,random,time,urllib.request
os.chdir(os.path.dirname(os.path.abspath(__file__)))
URL=os.environ.get("OLLAMA_URL","http://192.168.0.31:11434"); OUT="data/trial3.json"
SYSTEM="""You write short dictionary definitions for English idioms on flashcards.
You get an idiom and its current wordy definition. Write a fresh, concise definition in plain, correct English. Keeping the full meaning matters more than being short.
The current definition is your only source of meaning. Even if you know another or better meaning, do not add it or use it instead.

Rules:
- Start directly with the meaning. Never open with "this idiom means", "used when", "a way of saying", "if you", "when someone" or similar.
- Match the idiom's grammar: verb idioms start with "to ...", descriptions are an adjective or adverb phrase, things are a noun phrase, whole-sentence sayings state the message or advice directly, never as "to ...".
- Keep every distinct sense, condition, degree, intention and consequence (separate senses with ";"). Leave out only illustrative details.
- Do not repeat the idiom. You may reuse a single word from it when the definition needs it; never lose meaning to avoid a word.
- At most 20 words, no final period.

Examples:
Idiom: spill the beans
Current: If you spill the beans, you reveal a secret or confidential information, often by accident.
Definition: to reveal a secret, often by accident

Idiom: over the moon
Current: Someone who is over the moon is extremely pleased about something that has happened.
Definition: extremely pleased about something that has happened

Idiom: a storm in a teacup
Current: This expression refers to a lot of unnecessary anger or worry about a matter that is not important.
Definition: unnecessary anger or worry about something unimportant

Idiom: actions speak louder than words
Current: This idiom means that what a person does is more important than what they say.
Definition: what people do matters more than what they say

Idiom: cry wolf
Current: If you cry wolf, you ask for help when you don't need it, so people may not believe you when you really do.
Definition: to ask for help unnecessarily, so that people may not believe you when it matters

Idiom: don't count your chickens before they hatch
Current: This expression means that you should not be too confident that something will be successful before it actually happens.
Definition: don't rely on something good until it has actually happened

Idiom: go off the rails
Current: If someone goes off the rails, they start behaving in a way that is not acceptable. If a plan goes off the rails, it stops working as intended.
Definition: to start behaving unacceptably; to stop working as intended

Idiom: Rome wasn't built in a day
Current: This expression is used to say that it takes a long time to do an important job.
Definition: important things take time to achieve

Reply with the definition only."""
STOP=set("own time day life way thing things people person make take good better best like know say see want need put come each every everyone other others before after a an the to of in on at for and or your one one's someone something somebody someone's be is are it its it's as with by from up out you not no do have get go that this my his her their there there's such than don't all what who how will can off over down into if when so but me i we us they them has had was were".split())
stem=lambda x:re.sub(r"(?<=...)('s|ing|ed|es|s|e)$","",x)
words=lambda s:re.findall(r"[a-z][a-z']*",s.lower().replace("’","'"))
LEAD=re.compile(r"(this|the|an?) (\w+ )?(idiom|expression|phrase|saying|term)\b|(this|it) (means|refers to)\b|(means|refers to|used (to|when|for))\b|(a|this is an?) (\w+ )?way of\b|to (say|describe)\b.*\b(that|as)\b|definition:|(if|when)\b",re.I)
def problems(p,g,limit=20):
    r=[]
    if not g: return ["it is empty"]
    if LEAD.match(g): r.append("it opens with a lead-in instead of the meaning")
    if " ".join(words(p)) in " ".join(words(g)): r.append("it repeats the whole idiom")
    key={stem(x) for x in words(p) if x not in STOP and len(x)>2}
    rep={stem(x) for x in words(g)}&key
    if rep and (len(rep)>1 or len(key)==1): r.append("it repeats idiom words: "+", ".join(sorted(x for x in set(words(g)) if stem(x) in rep)))
    if len(g.split())>limit: r.append(f"it has {len(g.split())} words, the limit is {limit}")
    if "\n" in g: r.append("it has more than one line")
    return r
def call(path,body):
    q=urllib.request.Request(URL+path,json.dumps(body).encode(),{"Content-Type":"application/json"})
    return json.load(urllib.request.urlopen(q,timeout=600))
if __name__=="__main__":
    d=json.load(open("../idioms.json"))
    hard=["trade secret","walk the talk","do the trick","make headway","keep up with the Joneses","zero-sum game","flat-out","no rest for the wicked","accidents will happen","walk the plank"]
    S=[i for i in d if i["phrase"].strip().lower() in {h.lower() for h in hard}][:10]
    random.seed(7); S+=random.sample([i for i in d if i not in S],30-len(S))
    res={}
    for m in ["gemma4:26b"]:
        res[m]=[]
        call("/api/generate",{"model":m})  # load first so timing excludes it
        for i in S:
            old=re.sub(r"<[^>]+>"," ",i["definition"]).strip()
            msgs=[{"role":"system","content":SYSTEM},{"role":"user","content":f"Idiom: {i['phrase']}\nCurrent: {old}\nDefinition:"}]
            t=time.time()
            rej=[]
            for n in range(3):
                g=call("/api/chat",{"model":m,"stream":False,"think":False,"options":{"temperature":0},"messages":msgs})["message"]["content"].strip().strip("\"“”").rstrip(".")
                bad=problems(i["phrase"],g)
                if not bad: break
                rej.append((g,bad)); msgs+=[{"role":"assistant","content":g},{"role":"user","content":"Rejected: "+"; ".join(bad)+". Write a corrected definition only."}]
            res[m].append(dict(phrase=i["phrase"],old=old,new=g,tries=n+1,bad=bad,rejected=rej,sec=round(time.time()-t,1)))
            json.dump(res,open(OUT,"w"),ensure_ascii=False,indent=1)
        call("/api/generate",{"model":m,"keep_alive":0})
    old1=json.load(open("data/trial2.json"))["gemma4:26b"]
    for a,b in zip(old1,res["gemma4:26b"]):
        assert a["phrase"]==b["phrase"]
        print(f"\n# {a['phrase']}{'  (same)' if a['new']==b['new'] else ''}\n  orig: {b['old']}\n  v2: {a['new']}\n  v3: {b['new']}  [{b['tries']} tries] {b['bad'] or ''}")
        for g,p in b["rejected"]: print("     rejected:",g,p)
    v=res["gemma4:26b"]; print("avg s",round(sum(x["sec"] for x in v)/30,1),"avg words",sum(len(x["new"].split()) for x in v)/30)
