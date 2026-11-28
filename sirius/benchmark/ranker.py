"""Sirius full-catalog ranker. Only rows on/before the cutoff enter Snapshot."""
import collections
import datetime
import json
from pathlib import Path
import re

import numpy as np

if __package__:
    from .lag_histogram import BINS, LagHistogram
else:
    from lag_histogram import BINS, LagHistogram

FEATURES = ["pop","segment","repeaters","recent","industry","cosine","ease","sequence","group_sequence","title","family",
            "lift_family","age","audience","basket","adjacent","profile_pop","lag","calendar","renewal","nearby_seq","family_time"]
SEQUENCE = FEATURES.index("sequence")
WEIGHTS = Path(__file__).with_name("weights.npy")
DEFAULT_WEEKS = 26
MAX_WEEKS = 2**53 - 1


def load_weights():
    weights = np.load(WEIGHTS, allow_pickle=False)
    if weights.shape != (len(FEATURES),) or not np.isfinite(weights).all():
        raise ValueError("Файл weights.npy не соответствует модели Sirius.")
    return weights


def purchase_age(value):
    if type(value) is not int or not 0 <= value <= MAX_WEEKS:
        raise ValueError("Давность покупки должна быть целым неотрицательным числом недель.")
    return value


def segment_profile(segment):
    return segment, "ЮЛ" if segment == "B2B" else "ФЛ", None, None


def week(date):
    return datetime.date.fromisoformat(date).toordinal()//7


def toks(s):
    return set(re.findall(r"[а-яёa-z]+|\d+",s.lower()))


class Ranker:
    def purchase_history(self, purchases):
        """Return first/last weeks per known SKU. Cold SKUs remain in the caller's ownership set."""
        history = {}
        for sku, weeks_ago in purchases:
            purchase_week = self.w - purchase_age(weeks_ago)
            index = self.idx.get(sku)
            if index is not None:
                first, last = history.get(index, (purchase_week, purchase_week))
                history[index] = (min(first, purchase_week), max(last, purchase_week))
        return history

    def score(self, profile, history, weights):
        features = self.features(*profile, history)
        scores = features @ weights if profile[0] == "B2B" else features[:, SEQUENCE]
        return features, scores

    def ret_top(self,scores,seen,k=3):
        a=np.asarray(scores).copy()
        a[list(seen)]=-np.inf
        cand=np.nonzero(np.isfinite(a))[0]
        return cand[np.lexsort((cand,-self.pop[cand],-a[cand]))[:k]].tolist()

    def features(self,seg,kind,industry,size,h):
        s=np.array(sorted(h))
        sg=self.pops[seg];pop=self.pop
        empty_pop = np.zeros_like(pop)
        weights=np.array([.3+.7*2**(-(self.w-h[j][1])/26.) for j in s])
        weights/=weights.sum()
        def norm_score(x):
            x=x.copy()
            x[s]=0
            return x / max(x.max(),1e-12)
        def vote(m):
            # Smooth rare edges; prevent a single ubiquitous origin from dominating.
            return weights @ (m[s]/(1+m[s].sum(axis=1,keepdims=True))**.65)
        rep=self.pops[("repeat",seg)]
        new=self.pops[("recent",seg)]
        group_bias=weights @ (self.g[s,None]==self.g[None,:])
        groupvote=vote(self.grpseq[self.g])
        cosine=weights@self.cos[s];e=np.maximum(0,weights@self.ease[s])
        seq=vote(self.seq);adj=vote(self.adj)
        sim=self.text[s].max(axis=0)
        b=self.co[s].sum(axis=0)
        ind=self.pops.get((seg,industry), empty_pop) if seg=="B2B" and industry not in (None,"Другое") else sg
        profile=self.pops.get((seg,kind), empty_pop)+self.pops.get((seg,size), empty_pop)
        lag=np.zeros(self.n);calendar=np.zeros(self.n);renew=np.zeros(self.n);gt=np.zeros(self.n)
        for weight,j in zip(weights,s):
            age=self.w-h[j][1]
            lo,hi=min(age//4,BINS-1),min((age+12)//4,BINS-1)
            lag+=weight*self.lag_histogram.sum_range(j,lo,hi)/(1+self.seq[j].sum())**.5
            fam=(self.g==self.g[j])
            # The numbered invoice cycle is visible in train-only product titles.
            if self.time_stages[j]:
                diff=self.time_stages-self.time_stages[j]
                expected=age/4.35
                window=np.maximum(0,np.maximum(expected-diff,diff-expected-2.8))
                compatible=fam & (diff>0) & (self.time_stages>0)
                calendar=np.maximum(calendar,np.exp(-1.5*window)*compatible)
            due=np.exp(-abs(48-age)/18)
            renew=np.maximum(renew,fam*self.is_renew*self.text[j]**2*due)
            gt=np.maximum(gt,fam*self.text[j]**2)
        nearby=weights@self.cross[s]
        scores=[np.log1p(pop),np.log1p(sg),np.log1p(rep),np.log1p(new),np.log1p(ind),
                norm_score(cosine)**.5,norm_score(e)**.5,norm_score(seq)**.5,norm_score(groupvote)**.5,sim**2,group_bias,
                np.sqrt(group_bias)*np.log1p(new),np.maximum(-4,-(self.w-self.latest)/13),np.log((sg+.5)/(pop+1)),
                norm_score(b)**.5,norm_score(adj)**.5,np.log1p(profile),norm_score(lag)**.5,calendar,renew,norm_score(nearby)**.5,gt]
        f=np.array(scores,dtype=np.float32).T
        return f

class Snapshot(Ranker):
    def __init__(self,cutoff,rows,clients):
        self.clients,self.cutoff=clients,cutoff
        self.w=week(cutoff)
        train = rows
        if any(row[2] > cutoff for row in train):
            raise ValueError("Snapshot accepts training rows only.")
        self.info={r[3]:(r[5] or "",r[6] or r[3]) for r in train}
        self.ids=sorted(self.info)
        self.idx={v:i for i,v in enumerate(self.ids)}
        self.n=n=len(self.ids)
        self.history=collections.defaultdict(dict)
        self.baskets=collections.defaultdict(set)
        weeks_by_client=collections.defaultdict(lambda:collections.defaultdict(set))
        groups=sorted({v[1] for v in self.info.values()})
        self.g=np.array([groups.index(self.info[i][1]) for i in self.ids])
        for order,c,date,item,*_ in train:
            j=self.idx[item]
            w=week(date)
            first,last=self.history[c].get(j,(w,w))
            self.history[c][j]=(min(first,w),max(last,w))
            self.baskets[(order,date)].add(j)
            weeks_by_client[c][j].add(w)
        self.co=np.zeros((n,n)); self.pair=self.co.copy();self.seq=self.co.copy();self.adj=self.co.copy()
        self.grpseq=np.zeros((len(groups),n))
        delay_counts=collections.Counter()
        self.pops=collections.defaultdict(lambda:np.zeros(n))
        self.latest=np.full(n,-99999)
        for basket in self.baskets.values():
            b=list(basket);self.co[np.ix_(b,b)] += 1
        for c,h in self.history.items():
            src=np.array(sorted(h))
            first=np.array([h[j][0] for j in src]); last=np.array([h[j][1] for j in src])
            np.maximum.at(self.latest,src,last)
            self.pair[np.ix_(src,src)] += 1
            seg,kind,industry,size=clients[c]
            for key in ("all",seg,(seg,kind),(seg,industry),(seg,size)):
                self.pops[key][src] += 1
            self.pops[("recent",seg)][src] += 2.**(-(self.w-last)/13.)
            later=first>np.min(first)
            self.pops[("repeat",seg)][src[later]]+=1
            if len(src)>1:
                # Each client votes once per directed pair; concurrent first occurrences never imply ordering.
                dist=first[None,:]-first[:,None]
                later=(dist>0)
                self.seq[np.ix_(src,src)]+=later
                after=np.where(later,dist,100000)
                self.adj[np.ix_(src,src)] += (later & (after==after.min(axis=1,keepdims=True)))
                for a,source in enumerate(src):
                    weekset=sorted(weeks_by_client[c][source])
                    j=np.nonzero(later[a])[0]
                    if j.size:
                        closest=np.array(weekset)[np.searchsorted(weekset, first[j],side="left")-1]
                        delta=first[j]-closest
                        bins=np.minimum(delta//4,BINS-1)
                        delay_counts.update(((source*BINS+bins)*n+src[j]).tolist())
                for g in set(self.g[src]):
                    earliest=first[self.g[src]==g].min()
                    self.grpseq[g,src[first>earliest]]+=1
        self.lag_histogram=LagHistogram.from_events(n,delay_counts)
        del delay_counts
        pop=self.pops["all"]
        self.cos=self.pair/(np.sqrt(pop[:,None]*pop[None,:])+5)
        self.pop=pop
        gram=self.pair.copy();gram.flat[::n+1]+=30
        precision=np.linalg.inv(gram)
        self.ease=-precision/precision.diagonal()[None,:]
        for m in (self.co,self.ease,self.cos,self.seq,self.adj):np.fill_diagonal(m,0)
        names=[toks(self.info[i][0]) for i in self.ids]
        tokens=sorted(set.union(*names));ti={v:j for j,v in enumerate(tokens)}
        vec=np.zeros((n,len(tokens)),dtype=np.float32)
        for j,t in enumerate(names):
            vec[j,[ti[k] for k in t]]=1
        vec*=np.log((n+1)/(1+vec.sum(axis=0)))+1
        vec/=np.maximum(np.linalg.norm(vec,axis=1,keepdims=True),1e-8)
        self.time_stages=np.array([int(mt.group(1)) if (mt:=re.search(r"\((\d{1,2})/12",self.info[i][0])) and "google workspace" in self.info[i][0].lower() else 0 for i in self.ids])
        self.is_renew=np.array([bool(re.search(r"renewal|продлен|продлён",self.info[i][0].lower())) for i in self.ids])
        self.text=vec@vec.T
        np.fill_diagonal(self.text,0)
        smooth=self.text.astype(float)**7
        np.fill_diagonal(smooth,0)
        smooth/=np.maximum(1.,smooth.sum(axis=1,keepdims=True))
        self.cross=smooth@(self.seq/np.maximum(2.,self.seq.sum(axis=1,keepdims=True)))


def fit(batch):
    # Listwise conditional cross-entropy. Variable-size catalogs get padded only for training.
    width=max(x.shape[1] for x,y,m in batch)
    def pad(a):
        spec=[(0,0)]*a.ndim;spec[1]=(0,width-a.shape[1])
        return np.pad(a,spec)
    x,y,m=(np.concatenate([pad(a[i]) for a in batch]) for i in range(3))
    use=y.any(axis=1);x,y,m=x[use],y[use],m[use]
    y=y.astype(np.float32)/y.sum(axis=1,keepdims=True);w=np.zeros(x.shape[2],np.float32)
    mom=np.zeros_like(w);var=np.zeros_like(w)
    flat=x.reshape(-1,len(w))
    for step in range(1,101):
        score=np.einsum("uif,f->ui",x,w,optimize=False)
        score[~m]=-1e8
        p=np.exp(score-score.max(axis=1,keepdims=True));p/=p.sum(axis=1,keepdims=True)
        g=((p-y).astype(np.float32).ravel()@flat)/len(y)+.025*w
        mom=.9*mom+.1*g;var=.999*var+.001*g*g
        w-=.08*(mom/(1-.9**step))/(np.sqrt(var/(1-.999**step))+1e-7)
    return w
