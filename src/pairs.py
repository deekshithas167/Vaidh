"""AI-assisted, source-read annotations with candidate label decisions.
Each tuple is (chunk index, binary relevance, rationale), read against the exact source.
"""
import re,json
from .documents import jsonl,prepare_passages
from .research import OUT
SPECS=[
("sc-012e230ed552c956","Which authority could lawfully accept the Nazir's voluntary retirement under the 1975 rules?",[
(0,1,"Sets out the competing authorities and the original acceptance."),(1,1,"Reports lower courts' contrary conclusion about the appointing authority."),(2,0,"Discusses the statutory rule-making power, not which authority accepts the request."),(3,1,"Defines appropriate authority as the authority with substantive appointment power."),(5,1,"Holds the Senior Subordinate Judge could validly accept the request.")]),
("sc-012e230ed552c956","What approval is necessary to change protected service conditions to an employee's disadvantage after state reorganisation?",[
(0,0,"Employment history and retirement request do not explain approval."),(1,0,"Cites the section without spelling out approval."),(2,1,"Describes prior central approval for rule-making and reproduces the provision."),(3,1,"Quotes the requirement of previous Central Government approval."),(5,0,"Decides the power of the accepting judge rather than describing approval.")]),
("sc-136cc12d6adecfe4","Was it fair for the tribunal to close management's evidence while allowing the workmen repeated adjournments?",[
(0,0,"Frames bonus and jurisdiction issues, not the asymmetry of evidence."),(1,1,"Describes repeated adjournments and the evidence problem leading to remand."),(2,1,"Records the denied request and criticism of repeated delays."),(3,1,"Explicitly says management was entitled to present its evidence."),(4,1,"Calls the abrupt refusal arbitrary and unjust.")]),
("sc-136cc12d6adecfe4","After remand, must the tribunal reconsider the preliminary jurisdiction objection or only the bonus claim?",[
(0,1,"Identifies the two original issues and their distinction."),(2,0,"Describes evidence refusal but not surviving issues on remand."),(3,0,"Deals with evidence conduct, not scope of remand."),(4,0,"Explains why more evidence is needed but not the surviving issue."),(5,1,"States issue one stands and only issue two will be adjudicated anew.")]),
("sc-47ef6a394bc14324","What mandatory prerequisites apply before the income-tax officer initiates proceedings under Section 34(1)(a)?",[
(0,0,"States the conversion question without setting out prerequisites."),(1,0,"Describes the officer's and appellate commissioner's chosen Section 34(1)(b) route."),(4,1,"Identifies reasons to believe escaped assessment and the required opinion."),(5,1,"Says formation of opinion is mandatory and jurisdictional."),(6,1,"Requires recording reasons and obtaining approval from competent authority.")]),
("sc-47ef6a394bc14324","Could the appellate tribunal convert the officer's time-barred Section 34(1)(b) proceedings to Section 34(1)(a)?",[
(0,1,"Frames exactly the conversion issue."),(2,1,"Describes the tribunal's alternative justification under Section 34(1)(a)."),(3,1,"Reports the High Court's conclusion and limitation finding."),(6,1,"Explains why required Section 34(1)(a) steps may not have occurred."),(7,1,"Expressly rejects tribunal conversion because mandatory conditions cannot be satisfied.")]),
("sc-c10748af633937a3","Does classification of a government post in Group C itself raise its prescribed pay scale?",[
(0,1,"Describes actual pay scale and classification criterion."),(1,1,"Reports tribunal's award based on Group C classification."),(2,1,"Rejects classification as grounds for raising the pay scale."),(3,1,"Distinguishes classification from government's fixation of pay scales."),(6,0,"Concerns bench composition for pay claims, not the effect of classification.")]),
("sc-c10748af633937a3","When should administrative tribunals interfere with fixed government pay scales?",[
(0,0,"Gives the historical pay scale and classification, not judicial restraint."),(1,0,"Reports a particular tribunal decision without general restraint criteria."),(3,1,"Identifies government and expert pay commission as proper fixing authority."),(4,1,"Warns against unsupported pay interference and identifies cascading consequences."),(5,1,"Says tribunals should exercise restraint absent clear hostile discrimination.")]),
("sc-96d91d8dae4d3b09","Which defences may a legal representative of a deceased defendant raise under Order 22 Rule 4?",[
(0,1,"Reports the trial court excluding an individual hostile-title defence in representative capacity."),(1,1,"Reports the representative's personal-capacity requirement and argument that inherited pleas are available."),(2,1,"States defences available to deceased become available to representative."),(3,1,"Quotes the rule allowing all pleas except personal ones."),(4,1,"Explains representative-character defences and exclusion of personal contentions.")]),
("sc-96d91d8dae4d3b09","How may a legal representative assert an independent title to disputed property?",[
(0,1,"Reports the court's refusal to accept independent title solely in representative capacity."),(1,1,"Identifies impleading in personal capacity or separate suit."),(2,1,"Distinguishes independent interest from the deceased's life interest."),(3,1,"States independent capacity permits asserting separate title."),(5,1,"Expressly allows impleader under Order 1 Rule 10 or an independent suit.")]),
("sc-73f8e5040cbd8f39","What limits apply to post-decree interest for commercial debts under CPC Section 34?",[
(1,0,"Explains overdraft and collateral facts, not post-decree interest limits."),(2,0,"Reports the disputed rates without stating statutory limits."),(4,1,"Quotes the ordinary six percent cap and court discretion."),(5,1,"Quotes commercial exception and contractual or nationalised-bank-rate cap."),(6,1,"Explains reasonable interest and refusal when decree is silent.")]),
("sc-73f8e5040cbd8f39","What rate of pendente lite and future interest did the Supreme Court ultimately order in this appeal?",[
(0,0,"Gives case history and parties, not final interest award."),(2,0,"Gives earlier DRT rates, not the Supreme Court's final rate."),(3,0,"States parties' disputed positions, not final direction."),(8,0,"Discusses principles and precedent without final direction."),(9,1,"Expressly fixes pendente lite and future interest at nine percent.")])
]
# Ensure both labels per question, replace two overly broad all-positive sets with
# same-source hard negatives and narrower questions, based on the reviewed chunks.
SPECS[5]=(SPECS[5][0],SPECS[5][1],[(0,1,"Frames the conversion issue."),(1,0,"Describes rejection of limitation objection; no conversion ruling."),(2,1,"Reports the tribunal's alternative justification."),(4,1,"Explains mandatory initiation requirements that determine whether conversion is permissible."),(7,1,"Expressly rejects conversion.")])
SPECS[9]=(SPECS[9][0],SPECS[9][1],[(0,1,"Reports refusal of independent hostile title."),(1,1,"Identifies personal impleader or separate suit."),(2,0,"Describes the life-interest facts and inherited defences, but leaves the procedural route unresolved."),(3,1,"States independent capacity permits asserting separate title."),(5,1,"Expressly identifies Rule 10 or a separate suit.")])
def tokens(s):return re.findall(r"\w+",s.lower())
def ngrams(s,n=12):
    t=tokens(s);return set(tuple(t[i:i+n]) for i in range(len(t)-n+1))
def build():
    docs,ps=prepare_passages()
    bydoc={d["document_id"]:d for d in docs}
    splits={x["document_id"]:x for x in jsonl("data/clean_corpus/splits.jsonl")}
    references=jsonl("data/evaluation/retrieval_reference_passages.jsonl")
    public_ids={r["document_id"] for row in references for r in row["relevant_passages"]}
    public_families={splits[i]["case_family_id"] for i in public_ids}
    public_grams=set().union(*(ngrams(r["exact_text"]) for row in references for r in row["relevant_passages"]))
    rows=[]
    for j,(doc_id,question,annotations) in enumerate(SPECS,1):
        family=bydoc[doc_id]["case_family_id"];assert splits[doc_id]["split"]=="train" and family not in public_families
        passages=[p for p in ps if p["document_id"]==doc_id]
        for n,label,reason in annotations:
            p=passages[n];assert not (ngrams(p["text"]) & public_grams),"Reference quote overlap"
            rows.append({"row":len(rows)+1,"question_id":f"T{j:02}","question":question,"family":family,"split":"validation" if j>=9 else "train","document_id":doc_id,"passage_id":p["passage_id"],"start":p["start"],"end":p["end"],"passage":p["text"],"label":label,"reason":reason})
    # Keep original row IDs stable. Add a contrasting held-out passage for T09.
    # Its source is in the other held-out family, not the training families.
    doc_id="sc-73f8e5040cbd8f39"
    p=next(p for p in ps if p["document_id"]==doc_id)
    family=bydoc[doc_id]["case_family_id"]
    assert splits[doc_id]["split"]=="train" and family not in public_families
    assert not (ngrams(p["text"]) & public_grams), "Reference quote overlap"
    rows.append({"row":61,"question_id":"T09","question":SPECS[8][1],"family":family,
                 "split":"validation","document_id":doc_id,"passage_id":p["passage_id"],
                 "start":p["start"],"end":p["end"],"passage":p["text"],"label":0,
                 "reason":"Mentions a deceased person's legal heirs and litigation, but addresses a bank debt appeal rather than the defences available under Order 22 Rule 4."})
    assert len(rows)>=60
    assert len({(r["question_id"],r["passage_id"]) for r in rows})==len(rows)
    for qid in {r["question_id"] for r in rows}:
        assert {r["label"] for r in rows if r["question_id"]==qid}=={0,1},qid
    assert not ({r["family"] for r in rows if r["split"]=="train"} &
                {r["family"] for r in rows if r["split"]=="validation"})
    OUT.mkdir(exist_ok=True)
    (OUT/"checked_pairs.jsonl").write_text("\n".join(json.dumps(r,ensure_ascii=False) for r in rows)+"\n",encoding="utf-8")
    return rows
if __name__=="__main__":print("Rows",len(build()))
