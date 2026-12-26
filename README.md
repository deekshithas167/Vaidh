# Vaidh — local legal evidence assistant

Individual Applied AI Developer assignment, Exploration Lab IIT Kanpur. AI tools helped draft code, annotations, tests and documentation. Candidate must review, reproduce and explain the implementation. All client and meeting material is synthetic; supplied public law is historical, not verified current legal advice.

## Setup (Windows PowerShell)
1. Install Python 3.11 and Tesseract OCR (English + Hindi). Keep the original `Applied_AI_Student_Pack` folder next to this README. Do not modify its data. `VAIDH_DATA` can override this folder location.
2. In PowerShell inside Vaidh:

```powershell
$env:Path += ";C:\Program Files\Tesseract-OCR"
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m src.prepare
.\.venv\Scripts\python.exe -m src.research
.\.venv\Scripts\python.exe -m src.reranker
.\.venv\Scripts\python.exe -m src.claims
.\.venv\Scripts\python.exe -m src.performance
.\.venv\Scripts\python.exe -m src.meeting_model --epochs 4
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m uvicorn src.app:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000. The pretrained bert-tiny model downloads on first training, so internet is needed for that preparation step; app inference uses local checkpoints. CPU training may take several minutes or longer. No paid API or GPU required. Stop with Ctrl+C. Restart app to reset cache and demo to Client A original reply. Existing generated artifacts are reused, or run preparation again to reproduce them. Delete only generated index/model files if rebuilding from scratch.

## Implementation and evaluation

- **Documents:** exact four mandated public PDF pages and five client PDFs, native text extraction or Tesseract OCR, source page rendering, amount/date/reference/law regex entities, SHA-256 identity, duplicate alias detection. Hindi native glyph corruption triggers OCR. OCR CER uses NFKC+whitespace normalisation; OCR may confuse alphanumeric references and new fonts. Conservative document-heading and explicit role/statement patterns identify party names and honorific-prefixed person names without hardcoded client names; arbitrary prose names may be missed. Uploaded file catalogue is in-memory, and new revision group assignment is limited to supplied versions.
- **Search:** 244 records / 1 million words / 6,960 passages (180 token windows, overlap 35). BM25 lexical search, dense 96-dimensional TF-IDF truncated SVD (latent semantic analysis, not pretrained neural embeddings), reciprocal rank fusion. Exact source text offsets and hashes, statute original mapped pages, court/date/type filters. Missing metadata excluded only when relevant filter set. Evidence answers select direct sentences and can omit opposing context; inspect citations.
- **Graph:** 12 public documents, selected from relevant document IDs and search results for Q01/Q03/Q09, no reference passage offsets injected. Links are text-supported, coarse contract-related section mentions rather than verified citations; ambiguous mentions possible. Filter constraints apply to destinations and source seeds. Graph off/on measurements are reproducible; no average improvement in development tests.
- **Reranker:** 61 AI-assisted source-read pairs (40 training, 21 validation), 12 questions in six distinct training-case families. Four families used for model fitting, two held-out families for validation; checked against public case families and overlapping 12-word sequences of supplied references. Candidate reviewed the original 60, retaining row 27 = 0 and changing rows 29 and 41 to 1. Row 61 is a contrasting T09 example from the other held-out family; added after the original review as an AI-assisted hard negative; the candidate should verify the new passage before submission. Logistic regression minimizes binary cross entropy. Word-feature baseline vs adding char 3–4 gram TF-IDF cosine (only feature ablation). Validation MRR@5 determines model; simpler model wins tie. Refit both on all labelled rows and freeze before comparing public candidate pools. Evaluation uses identical top-20 Hybrid pools and both Recall@5 and MRR@5. Matching: same document and hash, at least 50% reference span overlap, each reference counted once. Reference anchors are nonexhaustive. [Logistic regression method](https://scikit-learn.org/stable/modules/linear_model.html#logistic-regression).
- **Evidence:** payment fields extracted from selected document statements; date omitted remains None. C03/C04 compare unchanged claim against different source versions. Claim checker uses scoped literal amount/date, provenance and negation checks; limited to simple payment assertions, not a general entailment model. Nine supplied cases used for evaluation only; reference statuses are scoring-only.
- **Meetings:** pretrained `prajjwal1/bert-tiny` with a custom 12-class head; train all weights with cross entropy on 80 train meetings. 10 dev meetings choose best epoch; 10 public_eval meetings compare initial and trained macro-F1, identical context/spans and mapping. Input includes exact span plus 240 chars on each side (max 128 tokens); labels never input. Minutes loaded via trained checkpoint; source-text presentation checks separate past payment dates and amounts from deadlines/legal references, mark unsupported role predictions for review, and preserve original predicted roles and metrics. Deadlines attach only to immediately adjacent actions; suggestions and rejected actions are not commitments. Some context and revisions can be misclassified; inspect evidence rather than trusting minutes. Candidate must verify actual model training and inspect Client A minutes; no scores asserted until local training completes.
- **Reliability:** server-side scope checks for client files, claim evidence, meeting source and cache. Cache includes matter and source version. Public law shared; no authentication required by assessment, local demo only. Performance compares same top-20 Hybrid requests over ten public queries, three rounds with bounded cache, checks exact ranking and metrics, samples process RAM. Unknown future data and GPU performance not measured. Invalid uploads return explicit error.

## Artifacts
`artifacts/foundation_metrics.json` (OCR and chunk counts); `retrieval_metrics.json` (per-query+graph results); `checked_pairs.jsonl`, `reranker_metrics.json`, word-feature model joblibs; `claim_metrics.json`; `performance_metrics.json`; `meeting_metrics.json`, `meeting_predictions.jsonl`, `meeting_checkpoint/`. The index is reproducible and can be omitted from submission ZIP. Do not include original dataset, .venv, runtime uploads, secrets, or private accounts. Only include submitted code and generated evaluation outputs as instructed; keep sharing restricted to reviewers.

## Demo
1. Documents: OCR, entity link, duplicate alias.
2. Research: petition-derived query, exact source, Hybrid + reranker, graph enabled on Q09 (statutory extract).
3. Evidence review: v1 vs v2, old link, claim C03/C04.
4. Meeting: predicted roles, linked draft minutes and metrics; switch to Client B and verify private meeting unavailable.
5. Checks: invalid PDF error, performance table, Client B invoice values.
