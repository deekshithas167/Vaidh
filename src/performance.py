"""Bounded in-memory search cache and same-workload benchmark."""
from collections import OrderedDict
import json,time,threading,platform
import joblib,psutil,numpy as np
from .research import OUT,query_rows,score
from .documents import jsonl

class SearchCache:
    def __init__(self,maxsize=64):
        self.entries=OrderedDict();self.maxsize=maxsize
        self.hits=0;self.lock=threading.Lock()
    def search(self,index,matter,question,filters,method="hybrid",limit=20,graph=False,source_version="typed"):
        # Private query strings are never reused across workspaces or versions.
        # The legal index is immutable within one process; rebuilding it resets cache.
        key=(id(index),matter,source_version,question,tuple(sorted((k,v) for k,v in filters.items() if k in ("court","decision_date_to","decision_date_from","document_type"))),method,limit,graph)
        with self.lock:
            if key in self.entries:
                self.hits+=1;self.entries.move_to_end(key);return self.entries[key]
        value=index.search(question,filters,method,limit,graph)
        with self.lock:
            self.entries[key]=value
            if len(self.entries)>self.maxsize:self.entries.popitem(last=False)
        return value

def main():
    ix=joblib.load(OUT/"research_index.joblib")
    queries=query_rows();refs={r["query_id"]:r["relevant_passages"] for r in jsonl("data/evaluation/retrieval_reference_passages.jsonl")}
    process=psutil.Process();cache=SearchCache()
    outputs={};report={}
    for variant in ("uncached","cached"):
        latencies=[];qualities=[];ranks=[];peak=[process.memory_info().rss];stop=threading.Event()
        def sample():
            while not stop.wait(.002):peak[0]=max(peak[0],process.memory_info().rss)
        thread=threading.Thread(target=sample);thread.start()
        for run in range(3):
            for q in queries:
                start=time.perf_counter()
                if variant=="cached":found,_=cache.search(ix,"matter-a",q["question"],q,source_version="petition~v1" if q["input_type"]=="petition" else "typed")
                else:found,_=ix.search(q["question"],q,"hybrid")
                latencies.append((time.perf_counter()-start)*1000)
                ranks.append([p["passage_id"] for p in found])
                qualities.append(score(found,refs[q["query_id"]]))
        stop.set();thread.join();peak[0]=max(peak[0],process.memory_info().rss)
        outputs[variant]=ranks
        report[variant]={"requests":len(latencies),"mean_ms":float(np.mean(latencies)),"median_ms":float(np.median(latencies)),"peak_process_rss_mib":peak[0]/2**20,"recall@5":float(np.mean([x["recall@5"] for x in qualities])),"mrr@5":float(np.mean([x["mrr@5"] for x in qualities])),"cache_hits":cache.hits if variant=="cached" else 0}
    assert outputs["cached"]==outputs["uncached"]
    result={"hardware":{"processor":platform.processor() or platform.machine(),"logical_cpus":psutil.cpu_count(),"ram_gib":round(psutil.virtual_memory().total/2**30,2),"platform":platform.platform()},"configuration":"Hybrid, top 20, graph off; ten queries x three rounds; cached includes ten cold and twenty hits; already-loaded full corpus index; process RSS peak sampled every 2 ms", "identical_ranks":True,"results":report}
    (OUT/"performance_metrics.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
    print(json.dumps(result,indent=2))
if __name__=="__main__":main()
