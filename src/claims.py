"""Conservative claim checker for the supplied evidence: permission, provenance,
amount/date/event consistency, negation. Expected labels are scoring-only."""
import re,json
from .documents import Registry,jsonl,normalized,AMOUNT,DATE
from .research import OUT

def assess(claim, evidence, provenance, document_id):
    c=normalized(claim).lower();s=normalized(evidence).lower()
    # Reject attempts to turn a private party's sentence into a court finding.
    if re.search(r"\b(?:court|judge|tribunal)\s+(?:found|held|established|confirmed)",c) and provenance=="private":
        return "unsupported","A party's assertion is not a court finding."
    dates=lambda t:{x.lower() for x in re.findall(DATE,t,flags=re.I)}
    amounts=lambda t:{re.sub(r"[^0-9.]","",x) for x in re.findall(AMOUNT,t,flags=re.I)}
    cd,sd=dates(c),dates(s);ca,sa=amounts(c),amounts(s)
    if cd and not cd.issubset(sd):return "unsupported","The cited passage does not state the claimed date (or states a different date)."
    if ca and not ca.issubset(sa):return "unsupported","The cited passage does not state the claimed amount."
    if re.search(r"\b(?:disputes?|denies|not|never|no agreement)\b",s) and re.search(r"\b(?:voluntary|agree|settled|fully paid)\b",c) and not re.search(r"\b(?:not|denies|disputes)\b",c):
        return "unsupported","The evidence explicitly disputes or denies the claimed agreement/settlement."
    if provenance=="public" and (ca or cd) and re.search(r"\b(?:paid|received|payment)\b",c):
        return "unsupported","A public legal passage cannot establish a specific private payment."
    attribution=re.search(r"\b(petitioner|respondent|reply|petition|note|party)\b.{0,30}\b(says|asserts|states|claims|alleges)\b",c)
    if attribution and ca and ca.issubset(sa) and re.search(r"\b(?:paid|received|receipt)\b",c) and re.search(r"\b(?:paid|received|receipt)\b",s):
        who=attribution.group(1)
        is_pet=who in ("petition","petitioner")
        is_rep=who in ("reply","respondent")
        if (is_pet and "petition" not in document_id) or (is_rep and "response" not in document_id):
            return "unsupported","The attribution does not match the cited document."
        if re.search(r"\b(?:not|never|denies)\s+(?:been\s+)?(?:paid|received)\b",s):
            return "unsupported","The payment/receipt is negated in the cited evidence."
        return "supported","The cited party statement explicitly contains the payment/receipt amount and any claimed date; this does not verify payment."
    if provenance=="private" and re.search(r"\b(?:paid|payment|received)\b",c) and not attribution:
        return "unsupported","Private assertion alone does not establish a payment as fact."
    return "needs review","The rule-based checker cannot establish entailment for this wording."

def evaluate_claims(registry=None):
    reg=registry or Registry();docs={d["document_id"]:d for d in jsonl("data/clean_corpus/documents.jsonl")}
    out=[]
    for row in jsonl("data/references/claim_checks.jsonl"):
        ev=row["cited_evidence"];doc=ev["document_id"];a,b=ev["offset_start"],ev["offset_end"];matter=row["matter_id"]
        permitted=True;quote=None;key=None
        try:
            if "version_id" in ev:
                key=doc+"~"+ev["version_id"]
                record=reg.extract(key,matter)
                quote=record["text"][a:b];prov="private" if record["scope"]!="public" else "public"
            else:
                d=docs[doc];assert d["text_sha256"]==ev["text_sha256"];quote=d["text"][a:b];prov="public"
            if normalized(quote)!=normalized(ev["exact_text"]):status,reason="needs review","Exact source-offset text did not match the checked citation."
            else:status,reason=assess(row["claim"],quote,prov,doc)
        except PermissionError:
            status,reason="unsupported","Citation inaccessible in this client workspace.";permitted=False;quote=None;key=None
        gold="supported" if row["reference_status"]=="supported_as_party_assertion" else "unsupported"
        out.append({"claim_id":row["claim_id"],"claim":row["claim"] if permitted else "[Claim uses inaccessible evidence; details withheld]","matter":matter,"status":status,"reason":reason,"expected":gold,"correct":status==gold,"document_id":doc if permitted else None,"key":key,"start":a if permitted else None,"end":b if permitted else None,"quote":quote})
    counts={x:sum(r["status"]==x for r in out) for x in ("supported","unsupported","needs review")}
    return {"accuracy":sum(r["correct"] for r in out)/len(out),"n":len(out),"counts":counts,"rows":out}
if __name__=="__main__":
    r=evaluate_claims()
    (OUT/"claim_metrics.json").write_text(json.dumps(r,indent=2,ensure_ascii=False),encoding="utf-8")
    print(json.dumps({"accuracy":r["accuracy"],"n":r["n"],"counts":r["counts"],"decisions":[[x["claim_id"],x["status"],x["expected"]] for x in r["rows"]]},indent=2))
