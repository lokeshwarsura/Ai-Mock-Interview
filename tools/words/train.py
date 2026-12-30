"""Trains the word-emotion model: GoEmotions (Google, Apache 2.0) on top of the sentence model the app already uses."""
import sys,json,numpy as np; from pathlib import Path
root,data,out=sys.argv[1:4]; sys.path.insert(0,root)
from backend.app import matching as m
from sklearn.neural_network import MLPClassifier; from sklearn.metrics import f1_score,accuracy_score
names=open(f"{data}/emotions.txt").read().split()
if len(names)==27: names.append("neutral")
GROUP={"happy":["amusement","excitement","joy","love"],"proud":["admiration","pride","approval"],"hopeful":["optimism","desire","caring","relief","gratitude"],
 "nervous":["fear","nervousness","embarrassment"],"unsure":["confusion","curiosity","realization","surprise"],"frustrated":["anger","annoyance","disapproval","disgust"],"disappointed":["sadness","disappointment","remorse","grief"],"neutral":["neutral"]}
G=list(GROUP); of={n:i for i,g in enumerate(G) for n in GROUP[g]}
def load(f):
    T,Y=[],[]
    for l in open(f"{data}/{f}.tsv",encoding="utf-8"):
        t,ids,_=l.rstrip("\n").split("\t"); g={of[names[int(i)]] for i in ids.split(",")}
        if len(g)==1 or (len(g)==2 and G.index("neutral") in g): T.append(t.replace("[NAME]","Sam")); Y.append(min(g))
    return T,np.array(Y)
def emb(T):
    order=np.argsort([len(t) for t in T]); E=np.zeros((len(T),384),np.float32)
    for i in range(0,len(T),64): j=order[i:i+64]; E[j]=m.embed([T[k] for k in j])
    return E
cache=Path(data)/"emb.npz"
if cache.exists(): z=np.load(cache); d={k:z[k] for k in z}
else:
    d={}
    for f in("train","dev","test"): T,Y=load(f); d[f+"X"],d[f+"Y"]=emb(T),Y; print(f,len(T),flush=True)
    np.savez(cache,**d)
X,Y=d["trainX"],d["trainY"]; print(dict(zip(G,np.bincount(Y))))
nets=[MLPClassifier((96,),alpha=1e-3,early_stopping=True,random_state=s,max_iter=40,batch_size=256).fit(X,Y) for s in range(2)]
prior=(np.bincount(Y)/len(Y))
def prob(X,a): p=sum(n.predict_proba(X) for n in nets)/len(nets)/prior**a; return p/p.sum(1,keepdims=True)
best=max(np.arange(0,1.01,.1),key=lambda a:f1_score(d["devY"],prob(d["devX"],a).argmax(1),average="macro"))
sent=np.array([1,1,1,2,0,2,2,0]) # 1 positive 2 negative 0 neutral; unsure counts as neutral
p=prob(d["testX"],best); g=p.argmax(1); t=d["testY"]
print("adjust",round(float(best),1),"test emotion right",round(accuracy_score(t,g),3),"macroF1",round(f1_score(t,g,average="macro"),3),"always-neutral",round((t==7).mean(),3))
print({G[i]:round(float((g[t==i]==i).mean()),2) for i in range(8)})
sp=np.stack([p[:,sent==k].sum(1) for k in range(3)],1); s=sp.argmax(1); print("sentiment right",round(float((s==sent[t]).mean()),3),"macroF1",round(f1_score(sent[t],s,average="macro"),3),"chance",round(float(np.bincount(sent[t]).max()/len(t)),3))
np.savez_compressed(out,names=np.array(G),adjust=(prior**-best).astype(np.float32),**{f"{k}{i}{j}":w.astype(np.float16) for i,n in enumerate(nets) for j in range(2) for k,w in(("w",n.coefs_[j]),("b",n.intercepts_[j]))})
