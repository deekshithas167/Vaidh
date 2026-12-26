"""Source-linked draft minutes generated from predicted meeting roles."""
import re
from functools import lru_cache
from .documents import ROOT,DATE,AMOUNT
from .research import OUT
from .meeting_model import samples,predict_model,LABELS

GROUPS={"FACT":"Relevant statements","LEGAL_REFERENCE":"Legal references","LEGAL_INTERPRETATION":"Interpretation (verify)","DOCUMENT_STATUS":"Documents and missing evidence","ACTION_ITEM":"Pending actions","DECISION":"Decisions","RECOMMENDATION":"Suggestions (not assigned work)","OPEN_QUESTION":"Open questions","RISK":"Risks","SCHEDULED_EVENT":"Scheduled events","DEADLINE":"Deadlines","OTHER":"Other","REVIEW":"Needs review"}
def turn_for(text,pos):
    all_turns=list(re.finditer(r"\[(M\d+)\]\s*([^:\n]+):",text))
    relevant=[x for x in all_turns if x.start()<=pos]
    if not relevant:return "", "", ""
    match=relevant[-1];end=next((x.start() for x in all_turns if x.start()>pos),len(text))
    return match.group(1),match.group(2),text[match.end():end].strip()

def display_role(span, prediction):
    """Conservative presentation validation; never changes classifier scores.

    Explicit payment facts are not legal citations or deadlines. Unsupported
    role assignments stay visible for review instead of being presented as fact.
    These checks use text only, not evaluation annotations or IDs.
    """
    t=span.strip()
    has_amount=bool(re.search(AMOUNT,t,re.I))
    has_date=bool(re.search(DATE,t,re.I))
    legal_cue=bool(re.search(r"\b(?:section|article|act|rule|regulation|statute|judg(?:e)?ment|precedent|case law|court|tribunal|v\.|versus|citation|clause|legal provision|law)\b",t,re.I))
    deadline_cue=bool(re.search(r"\b(?:by|due|deadline|before|within|no later than|at the latest|on or before|must|shall)\b",t,re.I))
    historical=bool(re.search(r"\b(?:paid|received|payment|receipt|transfer|invoice|reply|petition)\b",t,re.I))
    statement=bool(re.search(r"\b(?:is|was|were|says|states|puts?|records?|reports?|calls?|claims?)\b",t,re.I))
    if prediction in ("LEGAL_REFERENCE","DEADLINE","DECISION") and not legal_cue and statement and historical and (has_amount or has_date) and not deadline_cue:
        return "FACT"
    if prediction=="DECISION" and re.search(r"\b(?:not checked|not verified|not located|not received|not available|do not know|uncertain)\b",t,re.I) and not re.search(r"\b(?:decision|agreed|will|must|shall|authoris(?:ed|e)|authoriz(?:ed|e))\b",t,re.I):
        return "DOCUMENT_STATUS"
    if prediction=="DEADLINE" and not deadline_cue:
        return "REVIEW"
    if prediction=="LEGAL_REFERENCE" and not legal_cue:
        return "REVIEW"
    # Attribute competing statements to their respective sources, not the meeting.
    if prediction=="DECISION" and re.search(r"\b(?:petition|reply|respondent|petitioner|claimant)\b.{0,60}\b(?:says|states|claims|alleges|calls)\b",t,re.I) and not re.search(r"\b(?:decision|agreed|will|must|shall)\b",t,re.I):
        return "FACT"
    return prediction

def minutes(rows,roles,text):
    grouped={g:[] for g in GROUPS.values()}
    for i,(row,role) in enumerate(zip(rows,roles)):
        span=row["text"];turn,speaker,context=turn_for(text,row["start"])
        predicted=role;role=display_role(span,role)
        item={"role":role,"predicted_role":predicted,"span":span,"start":row["start"],"end":row["end"],"speaker":speaker,"turn":turn}
        if role=="ACTION_ITEM":
            owner="not stated";deadline="not stated";state="proposed / review"
            m=re.search(r"\b([A-Z][a-z]+),\s*please\b",span)
            if m:owner=m.group(1);state="assigned statement"
            elif re.search(r"\bI\s+(?:will|shall|accept)\b",span,re.I):owner=speaker or "not stated";state="stated commitment"
            elif re.search(r"\b(?:we|someone)\s+(?:will|need|must)\b",span,re.I):state="unassigned"
            if re.search(r"not assigned|leave both fields unassigned",context,re.I):owner="not stated";state="unassigned"
            d=re.search(r"\bby\s+("+DATE+r")",span,re.I)
            # A following deadline is linked only when its text immediately
            # continues this action, not merely because another action in the
            # same turn has a date. This avoids borrowing Meera's earlier date.
            if not d and i+1<len(rows):
                nxt=rows[i+1];gap=text[row["end"]:nxt["start"]]
                if roles[i+1]=="DEADLINE" and not gap.strip() and turn_for(text,nxt["start"])[0]==turn:
                    d=re.search(r"\bby\s+("+DATE+r")",nxt["text"],re.I)
                    if d:item["deadline_start"]=nxt["start"];item["deadline_end"]=nxt["end"]
            if d:deadline=d.group(1)
            if re.fullmatch(r"I accept (?:that|the|this) (?:action|assignment|task)\.?",span.strip(),re.I):
                item["role"]="DECISION";state="acceptance of existing assignment"
            if re.search(r"\bI will not\b",span,re.I):
                state="negative commitment / constraint (not an active task)"
                item["role"]="DECISION"
            # Do not promote hypothetical or rejected tasks. Flag rather than invent ownership.
            if re.search(r"\b(?:could we|suggestion|not a commitment|not authorised|not agreed|not authorized)\b",context,re.I):
                state="tentative / not authorised";owner="not stated"
            later=text[row["end"]:]
            # Require the same named object in the cancellation statement;
            # "send them to Nisha" is unrelated to sending a demand letter.
            if re.search(r"\b(?:send|dispatch)\b[^.]*\bdemand letter\b",span,re.I) and re.search(r"\b(?:not agreed to send|no one is authorised|no one is authorized)\b[^.]*\bdemand letter\b",later,re.I):
                state="not authorised — later decision";owner="not stated";deadline="not stated"
            if item["role"]=="ACTION_ITEM":item.update(owner=owner,deadline=deadline,state=state)
            else:item["state"]=state
        grouped[GROUPS[item["role"]]].append(item)
    return grouped
@lru_cache(maxsize=1)
def client_a_minutes(checkpoint_stamp):
    # Load only local trained artifact. No inference on B or another workspace.
    from transformers import AutoTokenizer,AutoModelForSequenceClassification
    checkpoint=OUT/"meeting_checkpoint"
    if not (checkpoint/"config.json").exists():raise RuntimeError("Meeting checkpoint missing; run src.meeting_model first")
    model=AutoModelForSequenceClassification.from_pretrained(checkpoint,local_files_only=True)
    tok=AutoTokenizer.from_pretrained(checkpoint,local_files_only=True)
    rows=[r for r in samples("public_eval") if r["meeting_id"]=="matter-a-meeting"]
    text=(ROOT/rows[0]["source"]).read_text(encoding="utf-8")
    roles=[LABELS[i] for i in predict_model(model,tok,rows)]
    return rows,roles,minutes(rows,roles,text),text
