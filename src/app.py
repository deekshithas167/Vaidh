"""Local web UI. No paid API or external service is required."""
from fastapi import FastAPI, HTTPException, UploadFile, File, Form
from fastapi.responses import HTMLResponse, Response, RedirectResponse
from html import escape
from urllib.parse import urlencode
from pathlib import Path
import fitz
from .documents import ROOT, Registry, payment, normalized, read_json
from .branding import LOGO_WEBP
app=FastAPI(title="Vaidh")
registry=Registry()

@app.get("/brand-logo.webp", include_in_schema=False)
def brand_logo():
    return Response(LOGO_WEBP, media_type="image/webp", headers={"Cache-Control":"public, max-age=3600"})

def e(s):return escape(str(s),quote=True)
def url(route,**kw):return route+"?"+urlencode(kw)
def source(key,matter,start=None,end=None):
    args={"key":key,"matter":matter}
    if start is not None:args.update(start=start,end=end)
    return e(url("/source",**args))
def page(title,body,matter="matter-a"):
    groups=(("Documents","/",("Documents","Source")),
            ("Research","/research",("Research","Public source","Evaluation","Reranker","Reranker evaluation")),
            ("Evidence review","/compare",("Evidence review",)),
            ("Claim checks","/claims",("Claim checks",)),
            ("Meeting","/meeting",("Meeting","Meeting minutes","Meeting source","Meeting model","Meeting model evaluation")),
            ("Checks","/checks",("Checks","Performance")))
    links="".join(f'<a href="{e(url(route,matter=matter))}" {"aria-current=page" if title in titles else ""}>{name}</a>' for name,route,titles in groups)
    return HTMLResponse(f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>{e(title)} | Vaidh</title><style>
    :root{{color-scheme:light;--ink:#2e2020;--wine:#681f32;--wine-deep:#3b131d;--champagne:#e6c7ab;--paper:#f6eee4;--line:#d7c3b4;--muted:#775f57;--display:"Bodoni MT","Didot","Georgia","Times New Roman",serif;--sans:system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}}
    *{{box-sizing:border-box}}
    body{{margin:0;background:radial-gradient(ellipse at 18% 5%,#49151e 0,transparent 51%),#160f12;color:#f3e8dc;font:15px/1.65 var(--sans);min-height:100vh}}
    header{{background:#170e12;border-bottom:1px solid #62323b}}
    .topbar,.navigation{{max-width:1320px;margin:auto;padding:0 36px;display:flex;align-items:center;gap:24px}}
    .topbar{{min-height:84px;justify-content:space-between}}
    .brand{{display:flex;gap:15px;align-items:center;text-decoration:none;color:var(--champagne)}}
    .brand:hover{{color:#fff5e5}}
    .brand-logo{{display:block;position:relative;width:138px;height:74px;flex:none;overflow:hidden}}
    .brand-logo img{{position:absolute;width:180px;height:180px;max-width:none;left:-17px;top:-53px;border:0;border-radius:0;pointer-events:none}}
    .brand-logo .wordmark{{clip-path:inset(29.5% 8.8% 40% 8.8%);filter:brightness(0) saturate(100%) invert(86%) sepia(21%) saturate(560%) hue-rotate(326deg) brightness(102%) contrast(91%)}}
    .brand-logo .flourish{{clip-path:inset(60.5% 20% 28% 25%)}}
    .brand-caption{{font-size:11px;color:#c9b0a5;border-left:1px solid #62323b;padding-left:16px;letter-spacing:.07em;text-transform:uppercase}}
    header form{{display:flex;align-items:center;gap:10px;margin:0;flex-wrap:wrap}}
    header label{{font-size:12px;color:#d4bcb0;letter-spacing:.04em}}
    header select{{background:#29171d;border-color:#77505a;color:#f6e8d8;color-scheme:dark}}
    header button{{background:#e5c5a9;color:#351722;border-color:#e5c5a9}}
    header button:hover{{background:#f6dcc6;color:#2e1420}}
    .navigation{{gap:22px;overflow-x:auto;white-space:nowrap;scrollbar-width:thin}}
    nav a{{padding:12px 3px 13px;text-decoration:none;color:#cdb5aa;font-size:13px;font-weight:550;border-bottom:2px solid transparent}}
    nav a:hover{{color:#fff3df}}
    nav a[aria-current]{{color:#f2d2b4;border-bottom-color:#e1b79b}}
    main{{max-width:1320px;margin:46px auto;padding:0 36px 64px}}
    h1{{font:400 clamp(34px,4.25vw,58px)/1.05 var(--display);letter-spacing:-.045em;color:#f4ddc8;margin:0 0 14px;overflow-wrap:anywhere}}
    h2{{font:400 25px/1.17 var(--display);letter-spacing:-.025em;margin:0 0 14px;overflow-wrap:anywhere;color:#4d1d29}}
    p{{margin:10px 0}}
    main>.muted{{color:#d4bfb6;max-width:90ch}}
    main>p>a{{color:#f1cbb2}}main>p>a:hover{{color:#fff4e9}}
    .workspace-hero{{position:relative;display:grid;grid-template-columns:minmax(0,1fr) auto;align-items:end;gap:30px;padding:32px 36px;margin:0 0 26px;isolation:isolate;overflow:hidden;border:1px solid #75404b;background:linear-gradient(115deg,#6b2634,#3d1722 58%,#24131a);border-radius:3px}}
    .workspace-hero h1{{font-size:clamp(39px,5.2vw,70px);margin:0 0 12px}}
    .workspace-hero .muted{{color:#e3c6b8;max-width:58ch;margin-bottom:0}}
    .workspace-label{{display:block;font-size:11px;font-weight:600;letter-spacing:.15em;text-transform:uppercase;color:#efcbb1;margin:0 0 14px}}
    .workspace-stats{{display:flex;align-items:stretch;min-width:240px;gap:0;margin:0}}
    .workspace-stats>div{{padding:5px 22px 5px 24px;border-left:1px solid #9b6970;min-width:0}}
    .workspace-stats dt{{font:400 42px/1 var(--display);color:#f3d7bd;letter-spacing:-.045em}}
    .workspace-stats dd{{margin:7px 0 0;color:#e3c6b8;text-transform:uppercase;letter-spacing:.065em;font-size:10px;white-space:nowrap}}
    .grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(280px,100%),1fr));gap:16px}}
    section{{background:var(--paper);color:var(--ink);border:1px solid #e5cfc0;border-radius:3px;padding:24px 26px;margin:19px 0;box-shadow:0 12px 24px #0a03061e;min-width:0;overflow-x:auto}}
    .grid>section{{margin:0}}
    .section-heading{{font:400 29px/1.15 var(--display);margin:32px 0 16px;color:#efcfb7;letter-spacing:-.025em;border-bottom:1px solid #6c4049;padding-bottom:12px}}
    .doc-card{{display:flex;flex-direction:column;align-items:flex-start;min-height:184px;border-top:3px solid #9c6067;transition:box-shadow .15s,border-color .15s}}
    .doc-card:hover{{border-top-color:#762e43;box-shadow:0 8px 20px #0a030655}}
    .doc-card h2{{font:400 24px/1.22 var(--display);margin:16px 0 5px;letter-spacing:-.025em}}
    .doc-card a{{margin-top:auto;padding-top:13px;display:block;width:100%;font-weight:650;font-size:13px;text-decoration:none;border-top:1px solid #dcc9bb}}
    .doc-card a:hover{{text-decoration:underline}}
    .doc-card p{{margin:4px 0 12px;font-size:13px}}
    a{{color:#74243a;text-underline-offset:3px;overflow-wrap:anywhere}}
    a:hover{{color:#420d21}}
    .muted{{color:#775f57}}
    .warn{{background:#fdf0dd;color:#573525;border:1px solid #d5ae7a;border-left:4px solid #b37c3b;border-radius:3px;padding:12px 16px}}
    .warn a{{color:#74243a}}
    button,select,input{{font:inherit;border:1px solid #c6ada2;border-radius:3px;padding:9px 12px;background:#fffaf5;color:var(--ink);max-width:100%;min-width:0}}
    button{{background:var(--wine);color:#fff6ed;border-color:var(--wine);font-weight:650;cursor:pointer;transition:background .12s}}
    button:hover{{background:var(--wine-deep)}}
    input[type=file]{{background:#fffaf5;max-width:100%;font-size:14px}}
    input[type=file]::file-selector-button{{background:#e8d9cc;color:#522436;font:inherit;font-weight:650;border:0;border-right:1px solid #c6ada2;padding:7px 10px;margin:-4px 10px -4px -5px;cursor:pointer}}
    input[type=checkbox]{{accent-color:var(--wine)}}
    :focus-visible{{outline:3px solid #c48b63;outline-offset:4px}}
    section form{{display:flex;gap:12px 15px;align-items:center;flex-wrap:wrap;margin:0 0 5px}}
    section form:has(input[name=question]){{display:block}}
    section form label{{font-weight:550;font-size:14px}}
    section form .grid{{margin-top:8px}}
    table{{border-collapse:separate;border-spacing:0;width:100%;font-size:14px}}
    td,th{{padding:13px 12px;border-bottom:1px solid #dfcfc2;text-align:left;vertical-align:top;overflow-wrap:anywhere}}
    th{{background:#e8d9cd;color:#4e2432;font-weight:680}}
    tr:hover td{{background:#f9f3eb}}
    pre{{white-space:pre-wrap;overflow-wrap:anywhere;line-height:1.75;font:14px/1.75 var(--sans)}}
    mark{{background:#f3d290;color:#35200d;border-radius:2px}}
    img{{max-width:100%;height:auto;border:1px solid #d6c3b5;border-radius:2px}}
    .tag{{display:inline-block;font-size:11px;font-weight:650;background:#eadbd0;color:#624335;padding:4px 8px;border-radius:2px;line-height:1.4}}
    .tag.private{{background:#4a1828;color:#f7e2cd}}
    .tag.different{{background:#f4dfc3;color:#744111}}
    .tag.good{{background:#dfe9db;color:#35583a}}
    @media(max-width:900px){{.workspace-hero{{grid-template-columns:1fr;gap:22px}}.workspace-stats>div:first-child{{padding-left:0;border-left:0}}}}
    @media(max-width:740px){{.topbar,.navigation{{padding:0 18px}}.topbar{{align-items:flex-start;padding-top:15px;padding-bottom:14px;flex-wrap:wrap;gap:15px}}.brand-caption{{display:none}}.navigation{{gap:18px}}main{{margin:28px auto;padding:0 18px 42px}}.workspace-hero{{padding:23px}}.workspace-hero .muted{{font-size:14px}}.workspace-stats{{min-width:0;flex-wrap:wrap}}.workspace-stats dt{{font-size:33px}}.workspace-stats>div{{padding:3px 15px}}section{{padding:17px}}nav a{{padding:9px 3px}}td,th{{padding:10px}}}}
    @media(prefers-reduced-motion:reduce){{*{{transition:none!important}}}}
    </style></head><body><header><div class="topbar"><a class="brand" href="{e(url("/",matter=matter))}"><span class="brand-logo"><img class="wordmark" src="/brand-logo.webp" alt="Vaidh"><img class="flourish" src="/brand-logo.webp" alt="" aria-hidden="true"></span><span class="brand-caption">Legal evidence workspace</span></a><form action="/" method="get"><label for="matter">Client workspace</label><select id="matter" name="matter"><option value="matter-a" {'selected' if matter=='matter-a' else ''}>Client A</option><option value="matter-b" {'selected' if matter=='matter-b' else ''}>Client B</option></select><button>Switch</button></form></div><nav class="navigation" aria-label="Workspace navigation">{links}</nav></header><main>{body}</main></body></html>""")
def permitted(matter):
    try:return registry.visible(matter)
    except PermissionError:raise HTTPException(403,"Unknown client workspace")
def extract(key,matter):
    try:return registry.extract(key,matter)
    except PermissionError:raise HTTPException(403,"Source unavailable in selected client workspace")
@app.get("/",response_class=HTMLResponse)
def home(matter:str="matter-a",message:str=""):
    records=permitted(matter)
    def card(r):
        label=r.get("title") or Path(r["path"]).name
        is_public=r["scope"]=="public"
        scope_label="Shared public" if is_public else ("Client A · Private" if matter=="matter-a" else "Client B · Private")
        return f'<section class="doc-card"><span class="tag {"" if is_public else "private"}">{e(scope_label)}</span><h2>{e(label)}</h2><p class="muted">Version {e(r["version_id"])} · Page {r["page"]}</p><a href="{source(r["key"],matter)}">Open source and extraction →</a></section>'
    private="".join(card(r) for r in records if r["scope"]==matter)
    public="".join(card(r) for r in records if r["scope"]=="public")
    cards=f'<h2 class="section-heading">Client documents</h2><div class="grid">{private}</div><h2 class="section-heading">Shared library samples</h2><div class="grid">{public}</div>'
    return page("Documents",f'<div class="workspace-hero"><div><span class="workspace-label">{e("Client A" if matter=="matter-a" else "Client B")} workspace</span><h1>Document workspace</h1><p class="muted">Review source pages and extracted details. Public samples are shared; private records are restricted to the selected client.</p></div><dl class="workspace-stats"><div><dt>{sum(r["scope"]==matter for r in records)}</dt><dd>Private documents</dd></div><div><dt>{sum(r["scope"]=="public" for r in records)}</dt><dd>Shared samples</dd></div></dl></div>{f"<p class=warn>{e(message)}</p>" if message else ""}<section><h2>Import a PDF</h2><form action="/upload" method="post" enctype="multipart/form-data"><input type="hidden" name="matter" value="{matter}"><input name="file" type="file" accept=".pdf" required><label> Language <select name="language"><option value="en">English</option><option value="hi">Hindi</option></select></label><label> Scope <select name="scope"><option value="private">Private client</option><option value="public">Shared public</option></select></label><label> Page <input name="page_number" type="number" value="1" min="1" style="width:70px"></label><button>Import</button></form></section>{cards}',matter)
@app.post("/upload")
async def upload(matter:str=Form(...),file:UploadFile=File(...),language:str=Form("en"),scope:str=Form("private"),page_number:int=Form(1)):
    permitted(matter)
    if scope not in ("private","public") or language not in ("en","hi"):raise HTTPException(400,"Invalid upload options")
    try:
        raw=await file.read(20_000_001)
        if len(raw)>20_000_000:raise ValueError("File too large (limit 20 MB)")
        r=registry.upload(raw,file.filename or "upload.pdf",matter,language,scope,page_number)
        msg=("Duplicate recognised (same SHA-256)" if r["duplicate"] else "Imported") + ": "+r["filename"]+" · "+r["sha256"]
    except Exception as exc:msg="Import failed at PDF validation: "+type(exc).__name__+" — "+str(exc)
    return RedirectResponse(url("/",matter=matter,message=msg),status_code=303)
@app.get("/source",response_class=HTMLResponse)
def show_source(key:str,matter:str="matter-a",start:int|None=None,end:int|None=None):
    r=extract(key,matter);t=r["text"]
    rendered=e(t)
    if start is not None and end is not None and 0<=start<end<=len(t):
        rendered=e(t[:start])+"<mark>"+e(t[start:end])+"</mark>"+e(t[end:])
    rows="".join(f'<tr><td>{e(x["label"])}</td><td><a href="{source(key,matter,x["start"],x["end"])}">{e(x["text"])}</a></td><td>{x["start"]}–{x["end"]}</td></tr>' for x in r["entities"])
    newer=[x for x in permitted(matter) if x["document_id"]==r["document_id"] and x["version_id"]>r["version_id"]]
    warning=f'<p class="warn">{e(r["warning"])}</p>' if r["warning"] else ""
    if newer:warning+=f'<p class="warn">This original source is immutable. A newer copy is available: <a href="{source(newer[0]["key"],matter)}">{e(newer[0]["version_id"])}</a>.</p>'
    return page("Source",f'<h1>{e(r.get("title") or Path(r["path"]).name)}</h1><p class="muted">Page {r["page"]} · {e(r["method"])} · {e(r["version_id"])}</p>{warning}<div class="grid"><section><h2>Original page</h2><img alt="Original PDF page" src="{e(url("/page.png",key=key,matter=matter))}"></section><section><h2>Extracted text</h2><pre>{rendered}</pre></section></div><section><h2>Detected entities</h2><table><tr><th>Type</th><th>Value / source</th><th>Character offsets</th></tr>{rows}</table><p class="muted">Rule-based amounts, dates, reference IDs, law references and explicit party/person names; review the original page.</p></section>',matter)
@app.get("/page.png")
def page_image(key:str,matter:str="matter-a"):
    r=extract(key,matter)
    with fitz.open(ROOT/r["path"]) as d:
        return Response(d[r["page"]-1].get_pixmap(matrix=fitz.Matrix(1.5,1.5),alpha=False).tobytes("png"),media_type="image/png")
@app.get("/compare",response_class=HTMLResponse)
def compare(matter:str="matter-a",reply:str=""):
    private=[r for r in permitted(matter) if r["scope"]==matter and not r["key"].startswith("upload-")]
    first=private[0]; options=[r for r in private if "response" in r["key"]]
    chosen=next((r for r in options if r["key"]==reply),options[0]); reply=chosen["key"]
    vals=[payment(extract(r["key"],matter)["text"]) for r in (first,chosen)]
    html=""
    for field in ["status","amount","date"]:
        cells=[]
        for r,v in zip((first,chosen),vals):
            x=v[field]
            cells.append(f'<a href="{source(r["key"],matter,x["start"],x["end"])}">{e(x["value"])}</a>' if x["value"] is not None else "Missing")
        disagree=vals[0][field]["value"]!=vals[1][field]["value"]
        html+=f'<tr><th>{e(field.title())}</th><td>{cells[0]}</td><td>{cells[1]}</td><td><span class="tag {"different" if disagree else "good"}">{"Differs / missing" if disagree else "Same statement"}</span></td></tr>'
    choices="".join(f'<option value="{e(r["key"])}" {"selected" if r["key"]==reply else ""}>{e(r["version_id"])}</option>' for r in options)
    older="".join(f'<p class="muted">Earlier reply: <a href="{source(r["key"],matter)}">Open {e(r["version_id"])} original source</a></p>' for r in options if r["version_id"]<chosen["version_id"])
    return page("Evidence review",f'<h1>Payment comparison</h1><p class="muted">These are parties’ assertions, not proof that payment occurred.</p><section><form><input type="hidden" name="matter" value="{matter}"><label>Current reply <select name="reply">{choices}</select></label> <button>Compare</button></form><table><tr><th>Field</th><th>{e(first["title"])}</th><th>{e(chosen["title"])}</th><th>Comparison</th></tr>{html}</table>{older}</section><p><a href="{e(url("/claims",matter=matter))}">Check cited claims</a> · <a href="{e(url("/meeting",matter=matter))}">Meeting minutes</a></p>',matter)
@app.get("/checks",response_class=HTMLResponse)
def checks(matter:str="matter-a"):
    permitted(matter)
    a=registry.aliases["data/raw_pdfs/statute_contract_source_hi.pdf"]
    b=registry.aliases["data/raw_pdfs/statute_contract_source_hi_duplicate.pdf"]
    r=registry.get(a,matter)
    return page("Checks",f'<h1>Reliability checks</h1><section><h2>Identical public uploads</h2><p>Original and alias resolve to {"the same immutable record" if a==b else "different records"}.</p><pre>{r["hash"]}</pre></section><section><h2>Failure test</h2><p>Import a deliberately invalid PDF on the document screen. The app reports which processing step failed without fabricating text.</p></section><section><h2>Performance</h2><a href="{e(url("/performance",matter=matter))}">Before and after benchmark</a></section>',matter)

# Research uses only corpus records; private petition is read solely to derive the question.
from .research import Index, OUT, petition_question, METHODS, query_rows
import json, re, joblib
from functools import lru_cache
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS

@lru_cache(maxsize=1)
def research_index():
    p=OUT/"research_index.joblib"
    if not p.exists(): raise RuntimeError("Search index missing. Run python -m src.research")
    return joblib.load(p)

def passage_link(p,matter):
    return e(url("/law-source",document_id=p["document_id"],start=p["start"],end=p["end"],matter=matter))

def terms(s):
    return set(re.findall(r"\b\w+\b",s.lower()))-ENGLISH_STOP_WORDS

def extractive_answer(question,results,matter):
    # Provide source sentences, not generated legal advice. Prefer question coverage
    # and diversify across source records. No reference answer is consulted.
    q=terms(question); evidence=[]; seen=set()
    if re.search(r"(?i)disput|voluntar|certificate|settlement",question):q |= {"coercion","duress","pressure","genuine","voluntary","exception"}
    for p in results[:5]:
        candidates=[s.strip() for s in re.split(r"(?<=[.!?])\s+",p["text"]) if 40<=len(s.strip())<=900]
        if not candidates:continue
        best=max(candidates,key=lambda x:len(q & terms(x)))
        if len(q & terms(best))<2 or best in seen:continue
        seen.add(best)
        a=p["start"]+p["text"].find(best)
        evidence.append((best,{**p,"start":a,"end":a+len(best)}))
        if len(evidence)==5:break
    if not evidence:return "<p class='warn'>The retrieved text is insufficient to answer reliably. Try a more specific question.</p>"
    return "".join(f'<p>“{e(s)}” <a href="{passage_link(p,matter)}">[Source {i}]</a></p>' for i,(s,p) in enumerate(evidence,1))
@app.get("/research",response_class=HTMLResponse)
def research(matter:str="matter-a",question:str="",method:str="hybrid",court:str="",date_to:str="",doc_type:str="",graph:bool=False,petition:bool=False):
    permitted(matter)
    if method not in (*METHODS,"reranker"):raise HTTPException(400,"Unknown search method")
    if petition:
        if matter!="matter-a":raise HTTPException(403,"Petition is unavailable for selected matter")
        question=petition_question(registry)
        court="Supreme Court of India"
    options="".join(f'<option value="{x}" {"selected" if x==method else ""}>{("Hybrid + reranker" if x=="reranker" else x.title())}</option>' for x in (*METHODS,"reranker"))
    types="".join(f'<option value="{x}" {"selected" if x==doc_type else ""}>{e(x.replace("_"," ").title()) or "All types"}</option>' for x in ("","judgment","statutory_extract"))
    form=f'<section><form><input type="hidden" name="matter" value="{matter}"><label>Research question</label><br><input name="question" value="{e(question)}" style="width:100%;margin:10px 0" placeholder="Ask about the supplied legal library"><div class="grid"><label>Method <select name="method">{options}</select></label><label>Court <select name="court"><option value="">All courts / unknown</option><option {"selected" if court else ""}>Supreme Court of India</option></select></label><label>Decisions on or before <input type="date" name="date_to" value="{e(date_to)}"></label><label>Document type <select name="doc_type">{types}</select></label><label><input type="checkbox" name="graph" value="true" {"checked" if graph else ""}> Follow graph links</label></div><p><button>Search legal library</button></p></form>'
    if matter=="matter-a":form+=f'<a href="{e(url("/research",matter=matter,petition="true",method=method,graph=str(graph).lower()))}">Derive research question from Client A petition</a>'
    form+="</section>"
    try: ix=research_index()
    except Exception as exc:
        return page("Research",f'<h1>Legal research</h1>{form}<section class="warn">Index loading failed: {e(exc)}</section>',matter)
    coverage=ix.coverage
    body=f'<h1>Legal research</h1><p class="muted">{coverage["records"]} records · {coverage["words"]:,} words · {coverage["passages"]:,} passages indexed by both sparse and dense methods. Dense means 96-dimensional latent semantic vectors (LSA).</p>{form}<p><a href="{e(url("/research-metrics",matter=matter))}">Open retrieval and graph evaluation</a> · <a href="{e(url("/reranker-metrics",matter=matter))}">Reranker training and evaluation</a></p>'
    if question.strip():
        results,paths=search_cache.search(ix,matter,question,{"court":court,"decision_date_to":date_to,"document_type":doc_type},"hybrid" if method=="reranker" else method,graph=graph and method!="reranker",source_version="petition~v1" if petition else "typed")
        if method=="reranker":
            try:
                selected,model=load_ranker()
                results=model.rerank(question,results)
                body+=f'<p class="muted">Using validation-selected {e(selected)} on the same top-20 Hybrid candidates (graph disabled).</p>'
            except Exception as exc:body+=f'<p class="warn">Reranker unavailable; showing original Hybrid order. {e(exc)}</p>'
        body+=f'<section><h2>Evidence-based answer</h2><p class="muted">Historical supplied sources only; not a determination of current law. These excerpts may include different positions and require legal review.</p>{extractive_answer(question,results,matter)}</section>'
        if graph:
            body+='<section><h2>Graph traversal</h2>'
            for p in paths:
                seed=p["seed"];dest=p["destination"]
                body+=f'<p>{("<a href="+chr(34)+passage_link(seed,matter)+chr(34)+">"+e(seed["document_id"])+"</a> → ") if seed else "Question / retrieved topic → "}{e(p["section"])} → <a href="{passage_link(dest,matter)}">{e(dest["document_id"])}</a></p><pre>{e(dest["text"])}</pre>'
            if not paths:body+='<p>No permitted graph relationship found. The original ranking is preserved.</p>'
            body+='</section>'
        for n,p in enumerate(results[:5],1):
            body+=f'<section><h2>{n}. {e(p["title"])}</h2><p class="muted">{e(p["document_id"])} · {e(p["decision_date"] or "date not supplied")} · score {p["score"]:.4f}</p><pre>{e(p["text"])}</pre><a href="{passage_link(p,matter)}">Open exact source span</a></section>'
        if not results:body+='<p class="warn">No records match these restrictions.</p>'
    return page("Research",body,matter)

@app.get("/law-source",response_class=HTMLResponse)
def law_source(document_id:str,start:int,end:int,matter:str="matter-a"):
    permitted(matter);ix=research_index()
    d=ix.docs.get(document_id)
    if not d or not 0<=start<end<=len(d["text"]):raise HTTPException(404,"Source span not found")
    snippet=d["text"][start:end]
    nearby=d["text"][max(0,start-600):start]
    after=d["text"][end:min(len(d["text"]),end+600)]
    pdf=""
    for m in d.get("page_map",[]):
        if max(start,m["offset_start"])<min(end,m["offset_end"]):
            pdf+=f'<p><a href="{e(url("/law-page.png",document_id=document_id,page_number=m["page"],matter=matter))}">Open original PDF page {m["page"]}</a></p>'
    return page("Public source",f'<h1>{e(d["title"])}</h1><p class="muted">{e(document_id)} · characters {start}–{end} · historical supplied text</p>{pdf}<section><pre>{e(nearby)}<mark>{e(snippet)}</mark>{e(after)}</pre></section>',matter)

@app.get("/law-page.png")
def law_page(document_id:str,page_number:int,matter:str="matter-a"):
    permitted(matter);d=research_index().docs.get(document_id)
    if not d or page_number not in [p["page"] for p in d.get("page_map",[])]:raise HTTPException(404,"Mapped PDF page not found")
    with fitz.open(ROOT/d["original_pdf"]) as pdf:
        return Response(pdf[page_number-1].get_pixmap(matrix=fitz.Matrix(1.5,1.5),alpha=False).tobytes("png"),media_type="image/png")
@app.get("/research-metrics",response_class=HTMLResponse)
def research_metrics(matter:str="matter-a"):
    permitted(matter)
    p=OUT/"retrieval_metrics.json"
    if not p.exists():return page("Evaluation","<h1>Run python -m src.research first</h1>",matter)
    report=json.loads(p.read_text(encoding="utf-8"))
    rows="".join(f'<tr><td>{e(m)}</td><td>{v["recall@5"]:.3f}</td><td>{v["mrr@5"]:.3f}</td></tr>' for m,v in report["averages"].items())
    grows="".join(f'<tr><td>Graph {"on" if m=="True" else "off"}</td><td>{v["recall@5"]:.3f}</td><td>{v["mrr@5"]:.3f}</td></tr>' for m,v in report["graph_averages"].items())
    indiv="".join(f'<tr><td>{e(r["query_id"])}</td><td>{e(r["method"])}</td><td>{r["recall@5"]:.3f}</td><td>{r["mrr@5"]:.3f}</td><td>{e(r["results"][0]["document_id"]) if r["results"] else "none"}</td></tr>' for r in report["per_query"] if not(matter=="matter-b" and r["query_id"]=="Q10"))
    return page("Evaluation",f'<h1>Retrieval evaluation</h1><p>{e(report["matching"])}</p><section><h2>Ten-case mean</h2><table><tr><th>Method</th><th>Recall@5</th><th>MRR@5</th></tr>{rows}</table></section><section><h2>Graph comparison (three cases)</h2><table><tr><th>Method</th><th>Recall@5</th><th>MRR@5</th></tr>{grows}</table></section><section><h2>Individual cases</h2><table><tr><th>ID</th><th>Method</th><th>Recall@5</th><th>MRR@5</th><th>First document</th></tr>{indiv}</table></section>',matter)
@lru_cache(maxsize=1)
def load_ranker():
    report=json.loads((OUT/"reranker_metrics.json").read_text(encoding="utf-8"))
    key=report["selected"]
    return key,joblib.load(OUT/(key+".joblib"))
@app.get("/reranker-metrics",response_class=HTMLResponse)
def reranker_metrics(matter:str="matter-a"):
    permitted(matter)
    p=OUT/"reranker_metrics.json"
    if not p.exists():return page("Reranker","<h1>Run python -m src.reranker first</h1>",matter)
    r=json.loads(p.read_text(encoding="utf-8")); counts=r["pair_counts"]
    rows="".join(f'<tr><td>{e(k)} {"(validation selected)" if k==r["selected"] else ""}</td><td>{r["validation"].get(k,{}).get("mrr@5","—")}</td><td>{v["recall@5"]:.3f}</td><td>{v["mrr@5"]:.3f}</td></tr>' for k,v in r["averages"].items())
    orders=""
    for x in r["public_predictions"]:
        if matter=="matter-b" and x["query_id"]=="Q10":continue
        order=" · ".join(f'{i+1}. <a href="{passage_link(p,matter)}">{e(p["document_id"])}</a> ({p["score"]:.3f})' for i,p in enumerate(x["results"][:5]))
        orders+=f'<tr><td>{e(x["query_id"])}</td><td>{e(x["method"])}</td><td>{order}</td></tr>'
    pairs=""
    with (OUT/"checked_pairs.jsonl").open(encoding="utf-8") as f:
        for line in f:
            x=json.loads(line)
            pairs+=f'<tr><td>{x["row"]}</td><td>{e(x["question"])}</td><td><a href="{passage_link(x,matter)}">{e(x["document_id"])}</a></td><td>{x["label"]}</td><td>{e(x["reason"])}</td><td>{e(x["split"])}</td></tr>'
    return page("Reranker evaluation",f'<h1>Reranker training and evaluation</h1><p>{counts["total"]} pairs · {counts["questions"]} questions · {counts["families"]} families · {counts["train"]} train / {counts["validation"]} validation rows</p><section><h2>Validation-selected model: {e(r["selected"])}</h2><p>{e(r["objective"])}. {e(r["ablation"])}. The first five of the same frozen Hybrid candidate pool are scored. No public tuning.</p><table><tr><th>Configuration</th><th>Validation MRR@5</th><th>Public Recall@5</th><th>Public MRR@5</th></tr>{rows}</table></section><section><h2>Top-five result orders</h2><table><tr><th>Query</th><th>Method</th><th>Order / score</th></tr>{orders}</table></section><section><h2>Source-linked annotation review</h2><table><tr><th>Row</th><th>Question</th><th>Source</th><th>Label</th><th>Reason</th><th>Split</th></tr>{pairs}</table></section>',matter)

from .claims import evaluate_claims,assess
from .performance import SearchCache
from .minutes import client_a_minutes
search_cache=SearchCache()
@app.get("/claims",response_class=HTMLResponse)
def claims(matter:str="matter-a"):
    permitted(matter)
    if matter!="matter-a":return page("Claim checks","<h1>Claim checks</h1><p>No supplied claim-check cases are assigned to Client B.</p>",matter)
    report=evaluate_claims(registry)
    rows=""
    for r in report["rows"]:
        link=(f'<a href="{source(r["key"],matter,r["start"],r["end"])}">Open exact evidence</a>' if r["key"] else f'<a href="{passage_link(r,matter)}">Open public source</a>' if r["document_id"] else "Access denied")
        rows+=f'<tr><td>{e(r["claim_id"])}</td><td>{e(r["claim"])}<p>{link}</p></td><td><span class="tag {"good" if r["status"]=="supported" else "different"}">{e(r["status"])}</span><p>{e(r["reason"])}</p></td><td>{e(r["expected"])}</td></tr>'
    return page("Claim checks",f'<h1>Claim verification</h1><p class="muted">Checks whether the passage supports the statement, not whether the events occurred. Limited payment-specific rules; not a general entailment model.</p><section><h2>Evaluation: {report["accuracy"]:.0%} on {report["n"]} supplied cases</h2><p>{report["counts"]["supported"]} supported · {report["counts"]["unsupported"]} unsupported · {report["counts"]["needs review"]} needs review</p><p>C03 and C04 hold the claim fixed and change only evidence version.</p><table><tr><th>ID</th><th>Claim / citation</th><th>Decision and reason</th><th>Expected</th></tr>{rows}</table></section>',matter)

@app.get("/meeting",response_class=HTMLResponse)
def meeting(matter:str="matter-a"):
    permitted(matter)
    if matter!="matter-a":return page("Meeting","<h1>Meeting minutes</h1><p>No meeting transcript is assigned to Client B.</p>",matter)
    checkpoint=OUT/"meeting_checkpoint"/"config.json"
    try:
        rows,roles,groups,text=client_a_minutes(checkpoint.stat().st_mtime_ns)
    except Exception as exc:
        return page("Meeting",f'<h1>Meeting minutes</h1><section class="warn">Meeting model could not be loaded: {e(type(exc).__name__)}. Run python -m src.meeting_model and ensure the trained checkpoint exists.</section>',matter)
    def mlink(a,b):return e(url("/meeting-source",matter=matter,start=a,end=b))
    body='<h1>Client A · Meeting minutes</h1><p class="muted">Source-linked draft organised using trained model predictions and checks for factual statements, historical dates and explicit commitments. Original model predictions are retained below.</p><p><a href="/meeting-metrics?matter=matter-a">Initial vs fine-tuned model evaluation</a></p>'
    for group,items in groups.items():
        if not items:continue
        body+=f'<section><h2>{e(group)}</h2>'
        for item in items:
            deadline_link=(f' <a href="{mlink(item["deadline_start"],item["deadline_end"])}">[Deadline source]</a>' if "deadline_start" in item else "")
            details=f'<p class="muted">Assignee: {e(item["owner"])} · Deadline: {e(item["deadline"])}{deadline_link} · {e(item["state"])}</p>' if "owner" in item else ""
            adjusted=f' <span class="tag">Display check: {e(item["predicted_role"])} → {e(item["role"])}</span>' if item["role"]!=item["predicted_role"] else ""
            body+=f'<p><strong>{e(item["speaker"])}</strong>: {e(item["span"])} <a href="{mlink(item["start"],item["end"])}">[{e(item["turn"])}]</a>{adjusted}</p>{details}'
        body+='</section>'
    body+='<section><h2>Predicted roles · all spans</h2><table><tr><th>Span</th><th>Predicted role</th><th>Transcript</th></tr>'
    for r,k in zip(rows,roles):body+=f'<tr><td>{e(r["span_id"])}</td><td>{e(k)}</td><td><a href="{mlink(r["start"],r["end"])}">{e(r["text"])}</a></td></tr>'
    body+='</table></section>'
    return page("Meeting minutes",body,matter)
@app.get("/meeting-source",response_class=HTMLResponse)
def meeting_source(start:int,end:int,matter:str="matter-a"):
    permitted(matter)
    if matter!="matter-a":raise HTTPException(403,"Meeting unavailable in selected workspace")
    text=(ROOT/"data/meetings/client_a_meeting.txt").read_text(encoding="utf-8")
    if not 0<=start<end<=len(text):raise HTTPException(404,"Meeting span not found")
    return page("Meeting source",f'<h1>Client A meeting · exact transcript</h1><p>Character offsets {start}–{end}</p><section><pre>{e(text[:start])}<mark>{e(text[start:end])}</mark>{e(text[end:])}</pre></section>',matter)
@app.get("/meeting-metrics",response_class=HTMLResponse)
def meeting_metrics(matter:str="matter-a"):
    permitted(matter)
    p=OUT/"meeting_metrics.json"
    if not p.exists():return page("Meeting model","<h1>Meeting model evaluation</h1><p>Run training first.</p>",matter)
    r=json.loads(p.read_text(encoding="utf-8"))
    rows=""
    for a,b in zip(r["initial"]["per_class"],r["fine_tuned"]["per_class"]):
        rows+=f'<tr><td>{e(a["label"])}</td><td>{a["count"]}</td><td>{a["precision"]:.3f} / {a["recall"]:.3f} / {a["f1"]:.3f}</td><td>{b["precision"]:.3f} / {b["recall"]:.3f} / {b["f1"]:.3f}</td></tr>'
    return page("Meeting model evaluation",f'<h1>Meeting model evaluation</h1><section><h2>Macro-F1: {r["initial"]["macro_f1"]:.3f} → {r["fine_tuned"]["macro_f1"]:.3f}</h2><p>Selected epoch {r["best_epoch"]} using dev macro-F1. Initial and trained model use same roles and context.</p><table><tr><th>Role</th><th>Public spans</th><th>Initial P / R / F1</th><th>Fine-tuned P / R / F1</th></tr>{rows}</table></section>',matter)
@app.get("/performance",response_class=HTMLResponse)
def performance(matter:str="matter-a"):
    permitted(matter);p=OUT/"performance_metrics.json"
    if not p.exists():return page("Performance","<h1>Run python -m src.performance first</h1>",matter)
    r=json.loads(p.read_text(encoding="utf-8"))
    rows="".join(f'<tr><td>{e(k)}</td><td>{v["requests"]}</td><td>{v["mean_ms"]:.2f}</td><td>{v["median_ms"]:.2f}</td><td>{v["peak_process_rss_mib"]:.1f}</td><td>{v["recall@5"]:.3f}</td><td>{v["mrr@5"]:.3f}</td><td>{v["cache_hits"]}</td></tr>' for k,v in r["results"].items())
    return page("Performance",f'<h1>Retrieval performance</h1><p>{e(r["configuration"])}</p><section><table><tr><th>Variant</th><th>Requests</th><th>Mean ms</th><th>Median ms</th><th>Peak RAM MiB</th><th>Recall@5</th><th>MRR@5</th><th>Hits</th></tr>{rows}</table><p>Rankings identical: {e(r["identical_ranks"])}. The bounded cache includes client, source version, query and filters. Benefits depend on repeat rate; cold queries still require full search. Larger corpora increase indexing and dense matrix scan cost. GPU may help neural inference, but is not needed for this small CPU search.</p></section>',matter)
