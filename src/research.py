"""Offline full-corpus retrieval with exact source offsets and fair evaluation."""
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path
import json, re, time, os
import numpy as np
import joblib
from sklearn.feature_extraction.text import CountVectorizer, TfidfTransformer
from sklearn.decomposition import TruncatedSVD
from sklearn.preprocessing import normalize
from .documents import ROOT, Registry, jsonl, prepare_passages

OUT=Path(__file__).resolve().parents[1]/"artifacts"
METHODS=("sparse","dense","hybrid")
GRAPH_TESTS=("Q01","Q03","Q09")
FILTERS=("court","decision_date_to","decision_date_from","document_type")

def petition_question(registry=None):
    r=(registry or Registry()).extract("matter-a-petition~v1","matter-a")
    text=" ".join(r["text"].split()).replace("ﬁ","fi")
    m=re.search(r"requests research on whether (.+?)\.",text,re.I)
    if m: return "Does "+m.group(1).replace(" prevents "," prevent ").rstrip("?")+"?"
    return "What legal issues arise from this petition? "+text[:500]

def is_allowed(p,filters):
    return all((
        not filters.get("court") or p["court"]==filters["court"],
        not filters.get("document_type") or p["document_type"]==filters["document_type"],
        not filters.get("decision_date_to") or bool(p["decision_date"] and p["decision_date"]<=filters["decision_date_to"]),
        not filters.get("decision_date_from") or bool(p["decision_date"] and p["decision_date"]>=filters["decision_date_from"])
    ))

def query_rows():
    return [{**r,"question":petition_question() if r["input_type"]=="petition" else r["question"]} for r in jsonl("data/evaluation/retrieval_queries.jsonl")]

class Index:
    def __init__(self):
        docs,self.passages=prepare_passages()
        self.docs={d["document_id"]:d for d in docs}
        self.coverage={"records":len(docs),"words":sum(len(d["text"].split()) for d in docs),"passages":len(self.passages)}
        self.vectorizer=CountVectorizer(lowercase=True,token_pattern=r"(?u)\b\w[\w'-]*\b",ngram_range=(1,1),dtype=np.float32)
        self.counts=self.vectorizer.fit_transform([p["text"] for p in self.passages]).tocsr()
        self.lengths=np.asarray(self.counts.sum(axis=1)).ravel()
        df=np.asarray((self.counts>0).sum(axis=0)).ravel()
        self.idf=np.log1p((len(self.passages)-df+0.5)/(df+0.5))
        self.tfidf=TfidfTransformer(sublinear_tf=True)
        matrix=self.tfidf.fit_transform(self.counts)
        self.svd=TruncatedSVD(n_components=96,n_iter=5,random_state=42)
        self.dense=normalize(self.svd.fit_transform(matrix)).astype(np.float32)
        self.graph={};self.graph_records=[]
    def scores(self,question):
        q=self.vectorizer.transform([question]); idx=q.indices
        # BM25 term weighting: classical lexical retrieval.
        term=self.counts[:,idx].toarray()
        k1,b=1.5,0.75
        denom=term+k1*(1-b+b*self.lengths[:,None]/max(self.lengths.mean(),1))
        sparse=((term*(k1+1)/denom)*self.idf[idx]).sum(axis=1)
        # LSA: low-dimensional corpus-trained semantic/topic vectors.
        vector=normalize(self.svd.transform(self.tfidf.transform(q)))[0]
        dense=self.dense@vector
        return sparse,dense
    def search(self,question,filters=None,method="hybrid",limit=20,graph=False):
        filters=filters or {}
        s,d=self.scores(question)
        allowed=np.array([i for i,p in enumerate(self.passages) if is_allowed(p,filters)],dtype=int)
        if not len(allowed):return [],[]
        rs=allowed[np.argsort(-s[allowed],kind="stable")]
        rd=allowed[np.argsort(-d[allowed],kind="stable")]
        rrf=defaultdict(float)
        for order in (rs[:100],rd[:100]):
            for rank,i in enumerate(order,1):rrf[int(i)]+=1/(60+rank)
        if method=="sparse": order=rs; scores=s
        elif method=="dense":order=rd; scores=d
        else:order=sorted(rrf,key=lambda i:-rrf[i]);scores=rrf
        chosen=[int(i) for i in order[:limit]]
        paths=[]
        if graph and self.graph:
            # Traverse section nodes from explicit query mentions or the top 3
            # returned source passages. Both the source and destination pass filters.
            sections=set(section_mentions(question))
            for i in chosen[:3]:sections.update(section_mentions(self.passages[i]["text"]))
            for section in sorted(sections):
                neighbors=[i for i in self.graph.get(section,[]) if is_allowed(self.passages[i],filters)]
                if not neighbors:continue
                candidates=sorted(neighbors,key=lambda i:-(float(s[i])+float(d[i])))
                best=candidates[0]
                seed=next((i for i in chosen[:3] if i in neighbors and i!=best),None)
                paths.append({"section":section,"seed":self.result(seed,s) if seed is not None else None,"destination":self.result(best,s),"query_mention":section in section_mentions(question)})
                if best not in chosen[:5]:
                    if best in chosen:chosen.remove(best)
                    chosen.insert(min(2,len(chosen)),best)
                break
        return [self.result(i,scores) for i in chosen[:limit]],paths
    def result(self,i,scores):
        return {**self.passages[i],"score":float(scores[i]),"index":int(i)}
    def build_graph(self,queries,reference_rows):
        # Assignment permits reference document IDs solely for graph subset selection.
        # No reference passage text or offsets are used to add graph edges.
        graph_docs=[]
        refs={r["query_id"]:r["relevant_passages"] for r in reference_rows}
        for q in queries:
            if q["query_id"] in GRAPH_TESTS:
                for r in refs[q["query_id"]]:
                    if r["document_id"] not in graph_docs: graph_docs.append(r["document_id"])
        for q in queries:
            if q["query_id"] in GRAPH_TESTS:
                found,_=self.search(q["question"],q,"hybrid",30)
                for p in found:
                    if p["document_id"] not in graph_docs and len(graph_docs)<12:graph_docs.append(p["document_id"])
        # Add only further public records if retrieval overlaps heavily.
        for key in self.docs:
            if len(graph_docs)>=12:break
            if key not in graph_docs:graph_docs.append(key)
        self.graph_records=graph_docs[:12]
        graph=defaultdict(list)
        for i,p in enumerate(self.passages):
            if p["document_id"] in self.graph_records:
                for section in section_mentions(p["text"]):graph[section].append(i)
        self.graph=dict(graph)
    def save(self):
        OUT.mkdir(exist_ok=True)
        joblib.dump(self,OUT/"research_index.joblib",compress=3)

def section_mentions(text):
    # Generic section numbers can be ambiguous across acts. Restrict to explicit
    # Contract Act context or statutory wording and sections in this excerpt.
    low=text.lower()
    if not any(x in low for x in ("contract","penalty","breach","compensation","damages")):return []
    return list(dict.fromkeys("Contract-related section "+m.group(1) for m in re.finditer(r"(?i)\b(?:sections?|s\.)\s*(73|74|75)\b",text)))

def score(results,references):
    """Fixed passage match: same version/document + >= 50% reference span covered."""
    matched=set();first=0
    for rank,p in enumerate(results[:5],1):
        for j,r in enumerate(references):
            if p["document_id"]!=r["document_id"] or p["text_sha256"]!=r["text_sha256"]:continue
            overlap=max(0,min(p["end"],r["offset_end"])-max(p["start"],r["offset_start"]))
            if overlap>=.5*(r["offset_end"]-r["offset_start"]):
                matched.add(j)
                if not first:first=rank
    return {"recall@5":len(matched)/len(references) if references else 0,"mrr@5":1/first if first else 0}

def result_brief(rows):
    return [{k:p[k] for k in ("passage_id","document_id","start","end","score")} for p in rows]

def evaluate(index):
    queries=query_rows()
    references=jsonl("data/evaluation/retrieval_reference_passages.jsonl")
    refs={r["query_id"]:r["relevant_passages"] for r in references}
    index.build_graph(queries,references)
    rows=[]
    for q in queries:
        for method in METHODS:
            results,_=index.search(q["question"],q,method)
            rows.append({"query_id":q["query_id"],"question":q["question"],"method":method,**score(results,refs[q["query_id"]]),"results":result_brief(results)})
    graphs=[]
    for q in queries:
        if q["query_id"] not in GRAPH_TESTS:continue
        for enabled in (False,True):
            found,paths=index.search(q["question"],q,"hybrid",graph=enabled)
            graphs.append({"query_id":q["query_id"],"enabled":enabled,**score(found,refs[q["query_id"]]),"results":result_brief(found),"paths":paths})
    def avg(r):return {k:float(np.mean([x[k] for x in r])) for k in ("recall@5","mrr@5")}
    return {"coverage":index.coverage,"dense_method":"96-dimensional TF-IDF truncated SVD (latent semantic analysis); not a pretrained neural model","matching":"same document and text_sha256, >=50% reference span overlap; each reference counted once","averages":{m:avg([r for r in rows if r["method"]==m]) for m in METHODS},"per_query":rows,"graph_records":index.graph_records,"graph_averages":{str(on):avg([r for r in graphs if r["enabled"]==on]) for on in (False,True)},"graph_tests":graphs}

def main():
    start=time.perf_counter();index=Index();print("Index built",index.coverage, "seconds",round(time.perf_counter()-start,2),flush=True)
    report=evaluate(index)
    # Pickled object must use the importable module name (python -m sets __main__).
    import sys
    if __name__=="__main__":
        sys.modules["src.research"]=sys.modules[__name__];Index.__module__="src.research"
    index.save()
    (OUT/"retrieval_metrics.json").write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding="utf-8")
    print(json.dumps({k:report[k] for k in ("coverage","averages","graph_averages","graph_records")},indent=2))
if __name__=="__main__":main()
