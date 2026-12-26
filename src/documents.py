"""Immutable, scoped source registry and page-level PDF processing."""
from pathlib import Path
import hashlib, json, re, subprocess, unicodedata, tempfile, os
import fitz

ROOT = Path(os.environ.get("VAIDH_DATA", Path(__file__).resolve().parents[1] / "Applied_AI_Student_Pack")).resolve()

def read_json(path):
    return json.loads((ROOT/path).read_text(encoding="utf-8"))

def jsonl(path):
    with (ROOT/path).open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]

def sha(data):
    return hashlib.sha256(data).hexdigest()

def normalized(text):
    return " ".join(unicodedata.normalize("NFKC", text).split())

def distance(a,b):
    row=list(range(len(b)+1))
    for i,x in enumerate(a,1):
        prev=row; row=[i]
        for j,y in enumerate(b,1):
            row.append(min(prev[j]+1,row[-1]+1,prev[j-1]+(x!=y)))
    return row[-1]

MONTHS=r"January|February|March|April|May|June|July|August|September|October|November|December"
AMOUNT=r"(?:(?:INR|Rs\.?|₹)\s*[\d,]+(?:\.\d+)?|[\d,]+\s*रुपये)"
DATE=rf"\b\d{{1,2}}\s+(?:{MONTHS})\s+\d{{4}}\b"
PATTERNS={"AMOUNT":AMOUNT,"DATE":DATE,"LAW_REFERENCE":r"(?i)\b(?:section|article)\s+\d+[A-Za-z]?(?:\(\d+\))?|धारा\s+\d+", "REFERENCE":r"\b(?:INV|PO|TXN)-[A-Z0-9-]+\b"}
def entities(text):
    items=[dict(label=label,text=m.group(),start=m.start(),end=m.end())
           for label,pattern in PATTERNS.items() for m in re.finditer(pattern,text)]
    # Conservative structure-aware entity rules. Discover party names from
    # document headings and statements rather than hardcoding client names.
    name=r"[A-Z][a-zA-Z]+(?:[ \t]+[A-Z][a-zA-Z]+){1,4}"
    candidates=set()
    for pattern in (
        r"(?m)^([A-Z][A-Z &.'-]{2,80})[ \t]+-[ \t]+(?:PETITION|RESPONSE|PRIVATE MATTER NOTE)\b",
        rf"(?m)^(?:[A-Z]\d+\.[ \t]+)?({name})(?=[ \t]+(?:claims payment|responds to|has a supplier dispute|says|states))",
        rf"\b(?:claims payment from|responds to|supplier dispute with)[ \t]+({name})(?=[ \t]+(?:under|concerning|for|on|regarding)\b|[.\n])",
    ):
        for match in re.finditer(pattern,text):candidates.add(("PARTY",match.group(1).strip()))
    for match in re.finditer(rf"\b(?:Mr\.|Mrs\.|Ms\.|Dr\.)[ \t]+({name})",text):
        candidates.add(("PERSON",match.group(1)))
    seen={(x["label"],x["start"],x["end"]) for x in items}
    for label,value in sorted(candidates):
        for m in re.finditer(r"(?<!\w)"+re.escape(value)+r"(?!\w)",text,re.I):
            key=(label,m.start(),m.end())
            if key not in seen:
                seen.add(key);items.append(dict(label=label,text=m.group(),start=m.start(),end=m.end()))
    return sorted(items,key=lambda e:(e["start"],e["end"],e["label"]))

def pdf_page(path,page,mode="native_text_or_ocr",language="en"):
    with fitz.open(path) as doc:
        p=doc[page-1]
        native=p.get_text()
        corrupted=not native.strip() or "\ufffd" in native or (language=="hi" and re.search(r"(?:िह करार|िून्\s*य|िहीं)",native))
        if mode=="ocr" or corrupted:
            lang={"en":"eng","hi":"hin"}[language]
            try:
                pix=p.get_pixmap(matrix=fitz.Matrix(3,3),alpha=False)
                result=subprocess.run(["tesseract","stdin","stdout","-l",lang,"--psm","6"],input=pix.tobytes("png"),capture_output=True,check=True,timeout=60)
                text=result.stdout.decode("utf-8")
                if not text.strip(): raise RuntimeError("OCR returned no text")
                return {"text":text,"method":"OCR "+lang,"warning":None}
            except (OSError,subprocess.SubprocessError,RuntimeError) as exc:
                return {"text":native,"method":"limited native fallback","warning":f"OCR ({lang}) unavailable or failed: {type(exc).__name__}. Verify visible page; text may be corrupted or missing."}
        return {"text":native,"method":"native PDF text","warning":None}

class Registry:
    def __init__(self):
        manifest=read_json("data/document_manifest.json")
        required=read_json("data/required_inputs.json")
        sample={s["path"]:s for s in required["pdf_processing_samples"]}
        self.records={}; self.aliases={}
        for rec in manifest["public_raw_documents"]+manifest["private_matter_documents"]:
            path=rec["path"]; raw=(ROOT/path).read_bytes()
            digest=sha(raw)
            if digest!=rec["sha256"]: raise ValueError("Supplied file hash mismatch: "+path)
            key=rec["document_id"]+"~"+rec["version_id"]
            if key in self.records:
                if self.records[key]["hash"]!=digest: raise ValueError("Conflicting immutable source identity")
                self.aliases[path]=key
                continue
            if path not in sample and not rec.get("matter_id"): continue
            spec=sample.get(path,{"pages":[1],"language":"en"})
            self.records[key]={**rec,"key":key,"hash":digest,"scope":rec.get("matter_id") or "public","page":spec["pages"][0],"mode":spec.get("mode","native_text_or_ocr"),"language":spec["language"]}
            self.aliases[path]=key
        self.cache={}
    def visible(self,matter):
        if matter not in ("matter-a","matter-b"): raise PermissionError("Unknown matter")
        return [r for r in self.records.values() if r["scope"] in ("public",matter)]
    def get(self,key,matter):
        if key not in {r["key"] for r in self.visible(matter)}: raise PermissionError("Source unavailable in selected matter")
        return self.records[key]
    def extract(self,key,matter):
        r=self.get(key,matter)
        # Cache key includes immutable version, hash and client boundary.
        ck=(matter,key,r["hash"],r["page"])
        if ck not in self.cache:
            result=pdf_page(ROOT/r["path"],r["page"],r["mode"],r["language"])
            self.cache[ck]={**r,**result,"entities":entities(result["text"])}
        return self.cache[ck]
    def upload(self,raw,name,matter,language="en",scope="private",page=1):
        available=self.visible(matter)
        digest=sha(raw)
        for r in available:
            if r["hash"]==digest and r["scope"]==("public" if scope=="public" else matter):
                return {"duplicate":True,"key":r["key"],"sha256":digest,"filename":name}
        # New uploads are private by default. Never compare against other matters.
        with fitz.open(stream=raw,filetype="pdf") as d:
            if not 1<=page<=len(d): raise ValueError("Page outside uploaded PDF")
        p=Path(__file__).resolve().parents[1]/"runtime"/matter/(digest+".pdf")
        p.parent.mkdir(parents=True,exist_ok=True); p.write_bytes(raw)
        source_scope="public" if scope=="public" else matter
        key=f"upload-{source_scope}-{digest}~v1"
        self.records[key]={"key":key,"document_id":key.split("~")[0],"version_id":"v1","hash":digest,"scope":source_scope,"path":str(p),"title":Path(name).name,"language":language,"page":page,"mode":"native_text_or_ocr"}
        return {"duplicate":False,"key":key,"sha256":digest,"filename":name}

def sentences(text):
    for m in re.finditer(r"[^.!?\n]+(?:[.!?]|\n|$)",text):
        if m.group().strip(): yield m.start(),m.end(),m.group().strip()

def payment(text):
    # Match positive payment/receipt statements, not invoice amounts, amounts due,
    # or mentions of old dates in revision notes. Preserve original offsets.
    flat=re.sub(r"\s"," ",text)
    fields={}
    def field(name,m,value):
        fields[name]={"value":value,"start":m.start(),"end":m.end(),"quote":text[m.start():m.end()]}
    received=re.search(r"(?i)(?:received\s+(?:only\s+)?"+AMOUNT+r"|"+AMOUNT+r"\s+was\s+(?:received|paid)(?:\s+on\s+"+DATE+r")?)",flat)
    if received:
        a=re.search(AMOUNT,received.group(),re.I)
        field("amount",received,a.group())
        d=re.search(DATE,received.group(),re.I)
        if d: field("date",received,d.group())
    full=re.search(r"(?i)payment was completed in full|payment was made in full|fully paid",flat)
    partial=re.search(r"(?i)"+AMOUNT+r"\s+remains unpaid|received only\s+"+AMOUNT,flat)
    # A negative statement must not be mistaken for a positive full payment.
    negated=re.search(r"(?i)\b(?:not|never)\s+(?:been\s+)?fully paid|payment\s+(?:was|is|has been)\s+not\s+(?:completed|made)\s+in full",flat)
    if partial: field("status",partial,"Partially paid")
    elif negated: field("status",negated,"Not fully paid")
    elif full: field("status",full,"Fully paid")
    for name in ("amount","date","status"): fields.setdefault(name,{"value":None,"quote":None})
    return fields

def prepare_passages(size=180,overlap=35):
    """Chunk the original corpus with exact character offsets, without recleaning."""
    docs=jsonl("data/clean_corpus/documents.jsonl")
    passages=[]
    for d in docs:
        tokens=list(re.finditer(r"\S+",d["text"]))
        for i in range(0,len(tokens),size-overlap):
            a=tokens[i].start(); b=tokens[min(i+size,len(tokens))-1].end()
            passages.append({"passage_id":f'{d["document_id"]}:{a}:{b}',"document_id":d["document_id"],"start":a,"end":b,"text":d["text"][a:b],"text_sha256":d["text_sha256"],"court":d.get("court"),"decision_date":d.get("decision_date"),"document_type":d["document_type"],"title":d["title"]})
            if i+size>=len(tokens): break
    return docs,passages
