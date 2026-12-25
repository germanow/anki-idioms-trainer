#!/usr/bin/env python3
"""Trial: can a model tell when a short gloss changes the meaning of the original definition?

Usage: check_trial.py MODEL (gemma4:31b answers PASS/FAIL, a decision model such as nimble gives probabilities).
Uses hand-labelled glosses from data/trial*.json plus planted errors; writes data/check_MODEL.json.
"""
import json,os,sys,time,urllib.request
os.chdir(os.path.dirname(os.path.abspath(__file__)))
URL=os.environ.get("OLLAMA_URL","http://192.168.0.31:11434"); M=sys.argv[1]
# (file, model): phrases whose gloss changes the meaning / borderline ones left out of the scoring
BAD={("trial1","gemma4:31b"):["herding cats","accidents will happen","zero-sum game"],
("trial1","gemma4:26b"):["score an own goal","school of hard knocks","keep up with the Joneses","tied to someone’s apron strings","trade secret","zero-sum game","blow a gasket","seen better days"],
("trial2","gemma4:26b"):["flat-out","zero-sum game","school of hard knocks","tied to someone’s apron strings","blow a gasket","seen better days","to be a big mouth"],
("trial3","gemma4:26b"):[]}
SKIP={("trial1","gemma4:31b"):["to each their own","walk the plank","talk the hind leg off a donkey","keep up with the Joneses","to be a big mouth","score an own goal","look before you leap"],
("trial1","gemma4:26b"):["walk the plank","a kickback","on the breadline","accidents will happen","to be a big mouth","look before you leap"],
("trial2","gemma4:26b"):["walk the plank","keep up with the Joneses","trade secret","accidents will happen","on the breadline","a kickback","talk the hind leg off a donkey"],
("trial3","gemma4:26b"):["walk the plank","talk the hind leg off a donkey"]}
PLANTED={"flat-out":"almost completely","walk the talk":"to do what you have said you would do, especially when others are watching",
"do the trick":"to do part of what is needed","keep up with the Joneses":"to try to have better possessions than others in order to appear more important",
"trade secret":"a company's secret production methods","accidents will happen":"things always go wrong, despite best efforts",
"make headway":"to finish what you are trying to achieve","score an own goal":"to intentionally harm one's own interests",
"on the breadline":"living with a modest but comfortable income","school of hard knocks":"learning through life's experiences as well as through formal education",
"cramp someone’s style":"to encourage someone to behave freely or perform to the best of their ability","herding cats":"the difficulty of coordinating people who want to work together",
"explore all avenues":"to try the most likely possibilities to achieve a result","look before you leap":"think carefully about possible problems after doing something",
"free for all":"an uncontrolled situation where a few people can do or say whatever they like","blow a gasket":"to become slightly annoyed",
"on the dole":"receiving financial assistance from family while unemployed","tied to someone’s apron strings":"to remain dependent on someone",
"next best thing":"exactly what is wanted, obtained in a different way","hit the airwaves":"to appear in newspapers to be interviewed or to promote something",
"to be a big mouth":"to tell lies about other people","a kickback":"money paid legally for favourable treatment",
"at a loss":"not knowing what to say","seen better days":"visibly aged, but still as good as new","to each their own":"everyone should have the same preferences"}
def call(path,body):
    q=urllib.request.Request(URL+path,json.dumps(body).encode(),{"Content-Type":"application/json"})
    return json.load(urllib.request.urlopen(q,timeout=600))
PROMPT="""Compare a new flashcard definition with the original definition. The original is authoritative, even if you know another meaning.
FAIL if the new one adds a meaning or restriction, loses a sense or important condition, or changes degree, intention, participants or consequence.
Different wording, removed boilerplate and omitted illustrative details are fine.
Reply with exactly PASS or FAIL."""
def judge(old,new):
    if "gemma" in M:
        a=call("/api/chat",{"model":M,"stream":False,"think":False,"options":{"temperature":0,"num_predict":5},"messages":[{"role":"system","content":PROMPT},{"role":"user","content":f"Original: {old}\nNew: {new}"}]})["message"]["content"]
        return {"fail":float("FAIL" in a)}
    n=lambda q,f,t:{"type":"noul","instructions":q,"criteria":{"false":f,"true":t}}
    a=call("/v1/systemone",{"model":M,"state":{"original":old,"new":new},"questions":{
        "lost":n("Does `new` leave out an important part of the meaning of `original`?","Only wording, boilerplate or illustrative details are missing","A sense, condition, degree, intention or consequence is missing"),
        "added":n("Does `new` say something that `original` does not say?","Everything in `new` is supported by `original`","`new` adds or changes a meaning, restriction or degree"),
        "same":n("Do `original` and `new` have the same meaning?","The meaning is different","The meaning is the same")}})["answers"]
    return {"lost":a["lost"]["noul"],"added":a["added"]["noul"],"different":1-a["same"]["noul"]}
items={}; olds={}
for k in BAD:
    for x in json.load(open(f"data/{k[0]}.json"))[k[1]]:
        olds[x["phrase"]]=x["old"]
        if x["phrase"] in SKIP[k]: continue
        items.setdefault((x["phrase"],x["new"]),"bad" if x["phrase"] in BAD[k] else "good")
assert all(p in olds for l in (*BAD.values(),*SKIP.values(),PLANTED) for p in l)
for p,g in PLANTED.items(): items[p,g]="planted"
judge("warm up","warm up"); t=time.time()
res=[dict(phrase=p,new=g,label=l,**judge(olds[p],g)) for (p,g),l in items.items()]
print(M,len(res),"checked,",round((time.time()-t)/len(res),2),"s each")
call("/api/generate",{"model":M,"keep_alive":0}) if "gemma" in M else None
json.dump(res,open(f"data/check_{M.replace(':','_')}.json","w"),ensure_ascii=False,indent=1)
pct=lambda l,f:f"{sum(map(f,[r for r in res if r['label']==l]))}/{sum(r['label']==l for r in res)}"
keys=[k for k in res[0] if k not in("phrase","new","label")]
for name,sc in [(k,lambda r,k=k:r[k]) for k in keys]+([("max of all",lambda r:max(r[k] for k in keys))] if len(keys)>1 else []):
    pos=[sc(r) for r in res if r["label"]!="good"]; neg=[sc(r) for r in res if r["label"]=="good"]
    auc=sum((a>b)+.5*(a==b) for a in pos for b in neg)/len(pos)/len(neg)
    print(f"{name}: separation {auc:.2f}")
    for c in ([.5] if len(keys)==1 else [.2,.3,.5,.7]):
        f=lambda r:sc(r)>=c
        print(f"  cutoff {c}: real errors caught {pct('bad',f)}, planted caught {pct('planted',f)}, good wrongly rejected {pct('good',f)}")
S=lambda r:max(r[k] for k in keys)
print("MISSED:",*[f"\n  {r['label']} {r['phrase']}: {r['new']} ({S(r):.2f})" for r in res if r["label"]!="good" and S(r)<.5])
print("WRONGLY REJECTED:",*[f"\n  {r['phrase']}: {r['new']} ({S(r):.2f})" for r in res if r["label"]=="good" and S(r)>=.5])
