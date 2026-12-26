import json
from pathlib import Path
from .documents import Registry, jsonl, normalized, distance, prepare_passages
OUT=Path(__file__).resolve().parents[1]/"artifacts"
def main():
    OUT.mkdir(exist_ok=True)
    r=Registry()
    pages=[]
    for rec in r.records.values():
        ex=r.extract(rec["key"],rec["scope"] if rec["scope"]!="public" else "matter-a")
        pages.append({k:ex[k] for k in ("key","scope","page","hash","method","warning","text","entities")})
    metrics=[]
    for ref in jsonl("data/references/ocr_ground_truth.jsonl"):
        p=next(p for p in pages if p["key"].startswith(ref["document_id"]+"~"))
        a,b=normalized(p["text"]),normalized(ref["reference_text"])
        metrics.append({"document":ref["document_id"],"method":p["method"],"reference_chars":len(b),"edit_distance":distance(a,b),"CER":distance(a,b)/len(b),"warning":p["warning"]})
    docs,passages=prepare_passages()
    ledger={"records":len(docs),"words":sum(len(d["text"].split()) for d in docs),"passages":len(passages),"unique_passage_ids":len(set(p["passage_id"] for p in passages)),"chunk_words":180,"overlap_words":35}
    assert ledger["records"]==244 and ledger["words"]==1000000
    # Don't persist private text in a report distributed to reviewers; regenerate in-app.
    report={"ocr":metrics,"corpus":ledger,"pages":[{k:v for k,v in p.items() if k not in ("text","entities")} for p in pages],"duplicate":{"alias_key":r.aliases["data/raw_pdfs/statute_contract_source_hi_duplicate.pdf"],"original_key":r.aliases["data/raw_pdfs/statute_contract_source_hi.pdf"]}}
    (OUT/"foundation_metrics.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print(json.dumps(report,indent=2,ensure_ascii=False))
if __name__=="__main__":main()
