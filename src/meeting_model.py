"""Fine-tune a compact pretrained BERT on supplied semantic spans, CPU-compatible.
Public evaluation is used only after model selection on the dev split.
"""
import argparse, json, os, time, hashlib
from pathlib import Path
import numpy as np
from sklearn.metrics import precision_recall_fscore_support
from .documents import ROOT,jsonl,read_json
from .research import OUT

MODEL="prajjwal1/bert-tiny"
LABELS=[x["name"] for x in read_json("data/meetings/label_schema.json")["labels"]]
LABEL_ID={v:k for k,v in enumerate(LABELS)}
def samples(split):
    rows=[]
    for meeting in jsonl("data/meetings/"+split+".jsonl"):
        raw=(ROOT/meeting["source_file"]).read_bytes()
        assert hashlib.sha256(raw).hexdigest()==meeting["source_sha256"]
        text=raw.decode("utf-8")
        for span in meeting["spans"]:
            a,b=span["offset_start"],span["offset_end"]
            assert span["text"]==text[a:b],span["span_id"]
            # Use the exact supplied span as first sequence, contextual text as
            # second sequence. No gold labels, origins or split in model input.
            context=text[max(0,a-240):a]+" [TARGET] "+text[b:min(len(text),b+240)]
            rows.append({"meeting_id":meeting["meeting_id"],"span_id":span["span_id"],"source":meeting["source_file"],"start":a,"end":b,"text":span["text"],"context":context,"label":LABEL_ID[span["label"]]})
    return rows
def metrics(rows,preds):
    y=[x["label"] for x in rows]
    p,r,f,n=precision_recall_fscore_support(y,preds,labels=list(range(len(LABELS))),zero_division=0)
    return {"macro_f1":float(np.mean(f)),"per_class":[{"label":l,"precision":float(p[i]),"recall":float(r[i]),"f1":float(f[i]),"count":int(n[i])} for i,l in enumerate(LABELS)]}
def predictions(rows,preds):
    return [{"meeting_id":x["meeting_id"],"span_id":x["span_id"],"source":x["source"],"start":x["start"],"end":x["end"],"reference":LABELS[x["label"]],"prediction":LABELS[int(y)]} for x,y in zip(rows,preds)]
def tokenized(tok,rows):
    return tok([r["text"] for r in rows],[r["context"] for r in rows],max_length=128,padding="max_length",truncation=True,return_tensors="pt")
def predict_model(model,tok,rows,batch=32):
    import torch
    model.eval();out=[]
    for i in range(0,len(rows),batch):
        x=tokenized(tok,rows[i:i+batch])
        with torch.no_grad():out.extend(model(**x).logits.argmax(-1).cpu().numpy().tolist())
    return out
def main():
    import torch
    from transformers import AutoTokenizer,AutoModelForSequenceClassification
    ap=argparse.ArgumentParser();ap.add_argument("--epochs",type=int,default=4);ap.add_argument("--batch",type=int,default=32);args=ap.parse_args()
    assert args.epochs>0
    torch.set_num_threads(min(4,os.cpu_count() or 1))
    torch.manual_seed(42); np.random.seed(42)
    train,dev,public=[samples(x) for x in ("train","dev","public_eval")]
    ids=lambda r:{x["meeting_id"] for x in r}
    assert not(ids(train)&ids(dev) or ids(train)&ids(public) or ids(dev)&ids(public))
    print("Spans",len(train),len(dev),len(public),flush=True)
    tok=AutoTokenizer.from_pretrained(MODEL)
    model=AutoModelForSequenceClassification.from_pretrained(MODEL,num_labels=12,id2label={i:l for i,l in enumerate(LABELS)},label2id=LABEL_ID)
    initial=predict_model(model,tok,public,args.batch) # retained for later reporting, never used to tune
    enc=tokenized(tok,train)
    y=torch.tensor([r["label"] for r in train])
    opt=torch.optim.AdamW(model.parameters(),lr=2e-4,weight_decay=.01)
    rng=torch.Generator().manual_seed(42)
    best=-1;logs=[];checkpoint=OUT/"meeting_checkpoint";checkpoint.mkdir(parents=True,exist_ok=True)
    for epoch in range(1,args.epochs+1):
        start=time.perf_counter();model.train();total=0;steps=0
        for batch in torch.randperm(len(train),generator=rng).split(args.batch):
            opt.zero_grad()
            x={k:v[batch] for k,v in enc.items()}
            loss=model(**x,labels=y[batch]).loss;loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(),1.0); opt.step()
            total+=float(loss.detach());steps+=1
        dev_pred=predict_model(model,tok,dev,args.batch);dev_score=metrics(dev,dev_pred)["macro_f1"]
        entry={"epoch":epoch,"train_loss":total/steps,"dev_macro_f1":dev_score,"seconds":time.perf_counter()-start}
        logs.append(entry);print(json.dumps(entry),flush=True)
        if dev_score>best:
            best=dev_score;model.save_pretrained(checkpoint);tok.save_pretrained(checkpoint);best_epoch=epoch
    trained=AutoModelForSequenceClassification.from_pretrained(checkpoint,local_files_only=True)
    final=predict_model(trained,tok,public,args.batch)
    report={"model":MODEL,"context":"exact span plus preceding/following 240 characters, 128 tokens","split_counts":{"train":len(train),"dev":len(dev),"public_eval":len(public)},"best_epoch":best_epoch,"training_logs":logs,"initial":metrics(public,initial),"fine_tuned":metrics(public,final)}
    (OUT/"meeting_metrics.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    with (OUT/"meeting_predictions.jsonl").open("w",encoding="utf-8") as f:
        for a,b in zip(predictions(public,initial),predictions(public,final)):
            f.write(json.dumps({**a,"initial":a["prediction"],"prediction":b["prediction"]})+"\n")
    print("Public macro-F1",report["initial"]["macro_f1"],"->",report["fine_tuned"]["macro_f1"],flush=True)
if __name__=="__main__":main()
