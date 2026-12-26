"""Supervised lightweight relevance model; validation by whole family.
No evaluation queries or references in feature fitting or parameter selection.
"""
from pathlib import Path
from collections import defaultdict
import re,json
import numpy as np
import joblib
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, TfidfVectorizer
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from .research import OUT,query_rows,score,result_brief
from .documents import jsonl
from .pairs import build

def words(s):
    return [x for x in re.findall(r"[a-z0-9]+",s.lower()) if x not in ENGLISH_STOP_WORDS]
def feat(q,p):
    a,b=words(q),words(p)
    aa,bb=set(a),set(b)
    overlap=aa&bb
    bi=lambda x:set(zip(x,x[1:]))
    qbi,pbi=bi(a),bi(b)
    return [len(overlap)/max(len(aa),1),len(overlap)/max(len(aa|bb),1),
            sum(x in bb for x in a)/max(len(a),1),sum(x in aa for x in b)/max(len(b),1),
            len(qbi&pbi)/max(len(qbi),1),np.log1p(len(b)),len(overlap)]
class Ranker:
    def __init__(self,chars):
        self.chars=chars
        self.char_model=TfidfVectorizer(analyzer="char_wb",ngram_range=(3,4),min_df=1,sublinear_tf=True)
        self.model=make_pipeline(StandardScaler(),LogisticRegression(C=1.0,random_state=42,max_iter=500))
    def features(self,questions,passages):
        arr=np.array([feat(q,p) for q,p in zip(questions,passages)])
        if self.chars:
            q=self.char_model.transform(questions);p=self.char_model.transform(passages)
            arr=np.column_stack([arr,np.asarray(q.multiply(p).sum(axis=1)).ravel()])
        return arr
    def fit(self,rows):
        qs=[r["question"] for r in rows];ps=[r["passage"] for r in rows]
        if self.chars:self.char_model.fit(qs+ps)
        self.model.fit(self.features(qs,ps),[r["label"] for r in rows])
        return self
    def predict(self,q,passages):
        return self.model.predict_proba(self.features([q]*len(passages),passages))[:,1]
    def rerank(self,q,results):
        if not results:return []
        sc=self.predict(q,[p["text"] for p in results])
        # Stable tie breaks use original candidate order.
        return [{**results[i],"score":float(sc[i]),"hybrid_score":results[i]["score"]} for i in np.argsort(-sc,kind="stable")]
def validation(model,rows):
    by=defaultdict(list)
    for r in rows:by[r["question_id"]].append(r)
    predictions=[];mrrs=[]
    for qid,pairs in by.items():
        s=model.predict(pairs[0]["question"],[p["passage"] for p in pairs]);order=np.argsort(-s,kind="stable")
        rr=next((1/(rank+1) for rank,i in enumerate(order[:5]) if pairs[i]["label"]),0)
        mrrs.append(rr)
        predictions.append({"question_id":qid,"mrr@5":rr,"order":[{"row":pairs[i]["row"],"label":pairs[i]["label"],"score":float(s[i])} for i in order]})
    return float(np.mean(mrrs)),predictions
def main():
    rows=build()
    tr=[r for r in rows if r["split"]=="train"];va=[r for r in rows if r["split"]=="validation"]
    assert not ({r["family"] for r in tr}&{r["family"] for r in va})
    configs={"word_features":False,"word_and_char_features":True}
    val={}
    for name,chars in configs.items():
        m=Ranker(chars).fit(tr);v,p=validation(m,va);val[name]={"mrr@5":v,"predictions":p}
    selected=max(configs,key=lambda k:val[k]["mrr@5"])
    print("Held-out results", {k:v["mrr@5"] for k,v in val.items()},"selected",selected,flush=True)
    # Retrain both after validation selection; freeze before touching public queries.
    import sys
    if __name__=="__main__":
        sys.modules["src.reranker"]=sys.modules[__name__];Ranker.__module__="src.reranker"
    models={k:Ranker(chars).fit(rows) for k,chars in configs.items()}
    for k,m in models.items():joblib.dump(m,OUT/(k+".joblib"))
    index=joblib.load(OUT/"research_index.joblib")
    refs={r["query_id"]:r["relevant_passages"] for r in jsonl("data/evaluation/retrieval_reference_passages.jsonl")}
    tests=[]
    for q in query_rows():
        pool,_=index.search(q["question"],q,"hybrid",limit=20,graph=False)
        orders={"hybrid":pool,**{k:m.rerank(q["question"],pool) for k,m in models.items()}}
        for k,order in orders.items():
            assert {p["passage_id"] for p in order}=={p["passage_id"] for p in pool}
            tests.append({"query_id":q["query_id"],"method":k,**score(order,refs[q["query_id"]]),"results":result_brief(order)})
    averages={k:{metric:float(np.mean([x[metric] for x in tests if x["method"]==k])) for metric in ("recall@5","mrr@5")} for k in ("hybrid",*configs)}
    report={"pair_counts":{"total":len(rows),"train":len(tr),"validation":len(va),"questions":len(set(r["question_id"] for r in rows)),"families":len(set(r["family"] for r in rows))},"selected":selected,"validation":val,"averages":averages,"public_predictions":tests,"objective":"Logistic regression binary cross entropy; rank by relevance probability","ablation":"only change char 3–4 gram TF-IDF cosine feature; same word overlap features, classifier and data","matching":"exact document/version and >=50% reference overlap"}
    (OUT/"reranker_metrics.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(json.dumps(averages,indent=2))
if __name__=="__main__":main()
