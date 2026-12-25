#!/usr/bin/env python3
"""Trial: can a decision model catch wrong details in the clearer gloss styles?

Usage: check_styles.py MODEL. Checks the "clearer" and "both" glosses in data/styles.json plus planted errors; writes data/check_styles_MODEL.json.
"""
import json,os,sys,time,urllib.request
os.chdir(os.path.dirname(os.path.abspath(__file__)))
URL=os.environ.get("OLLAMA_URL","http://192.168.0.31:11434"); M=sys.argv[1]
PLANTED={"shoo-in":"a person who has just won a competition or election","pop one’s cork":"to celebrate something in a noisy way","reap the harvest":"to get rewards that someone else worked for",
"the writing is on the wall":"signs that something good is about to happen","go to great lengths / pains":"to travel a long way to achieve something","raise Cain":"to bring up a child badly",
"keep body and soul together":"to stay calm in a difficult situation","after someone’s blood":"wanting to be related to someone","shoot straight":"to be direct in a rude and hurtful way",
"pep talk":"a speech that warns someone about their bad behavior","catch napping":"to find someone sleeping at work","asleep at the switch":"too tired to continue working",
"on your tod":"drunk","in this day and age":"at a very old age","send a shiver down your spine":"to cause a sudden feeling of cold","dab hand at something":"new to an activity but keen to learn it",
"jump the shark":"to take a dangerous risk and succeed","hedge your bets":"to risk everything on one choice","cast in concrete":"heavy and difficult to move","Dutch courage":"courage shown in a hopeless situation",
"namby-pamby":"spoiled and demanding","star-crossed lovers":"lovers who were destined to be happy together","foot the bill":"to refuse to pay for something","a dust up":"a thorough cleaning","swing the lead":"to take charge of a group"}
def call(path,body):
    q=urllib.request.Request(URL+path,json.dumps(body).encode(),{"Content-Type":"application/json"})
    return json.load(urllib.request.urlopen(q,timeout=300))
n=lambda q,f,t:{"type":"noul","instructions":q,"criteria":{"false":f,"true":t}}
Q={"wrong":n("Is `new` a wrong or misleading definition of `idiom`?","`new` gives the usual meaning of `idiom`","`new` gives a different meaning or includes a detail that is not true of `idiom`"),
"contradicts":n("Does `new` conflict with `original`?","`new` agrees with `original`, or explains it more fully","`new` says something incompatible with `original`"),
"added":n("Does `new` say something that `original` does not say?","Everything in `new` is supported by `original`","`new` adds or changes a meaning, restriction or degree")}
S=json.load(open("data/styles.json")); by={x["phrase"]:x for x in S}; assert not PLANTED.keys()-by.keys()
items=[(x,x[k],k) for x in S for k in("clearer","both")]+[(by[p],g,"planted") for p,g in PLANTED.items()]
def judge(x,g): return {k:v["noul"] for k,v in call("/v1/systemone",{"model":M,"state":{"idiom":x["phrase"],"original":x["old"],"new":g},"questions":Q})["answers"].items()}
judge(S[0],"x"); t=time.time()
res=[dict(phrase=x["phrase"],new=g,label=l,**judge(x,g)) for x,g,l in items]
print(M,len(res),"checked",round((time.time()-t)/len(res),2),"s each")
call("/api/generate",{"model":M,"keep_alive":0})
json.dump(res,open(f"data/check_styles_{M}.json","w"),ensure_ascii=False,indent=1)
for name,f in [(k,lambda r,k=k:r[k]) for k in Q]+[("max(wrong,contradicts)",lambda r:max(r["wrong"],r["contradicts"]))]:
    print(name,*[f"| {c}: "+", ".join(f"{l} {sum(f(r)>=c for r in res if r['label']==l)}/{sum(r['label']==l for r in res)}" for l in("planted","clearer","both")) for c in(.2,.35,.5,.7)])
f=lambda r:max(r["wrong"],r["contradicts"])
print("planted, lowest",[(r["phrase"],round(f(r),2)) for r in sorted((r for r in res if r["label"]=="planted"),key=f)[:6]])
print("generated, highest",*[f"\n {f(r):.2f} [{r['label']}] {r['phrase']}: {r['new']}" for r in sorted((r for r in res if r["label"]!="planted"),key=f,reverse=True)[:14]])
