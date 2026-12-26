"""Package the already-tested Vaidh project without installing or training anything."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import json, sys, subprocess, os
from importlib.metadata import version, PackageNotFoundError

root = Path(__file__).resolve().parent
out = root / "Vaidh_Submission.zip"
artifacts = root / "artifacts"
required = [
    "README.md", "requirements.txt", "Vaidh_Technical_Report.pdf",
    "artifacts/foundation_metrics.json", "artifacts/retrieval_metrics.json",
    "artifacts/checked_pairs.jsonl", "artifacts/reranker_metrics.json",
    "artifacts/word_features.joblib", "artifacts/word_and_char_features.joblib",
    "artifacts/claim_metrics.json", "artifacts/performance_metrics.json",
    "artifacts/meeting_metrics.json", "artifacts/meeting_predictions.jsonl",
    "artifacts/meeting_checkpoint/config.json",
]
missing = [x for x in required if not (root / x).is_file()]
checkpoint = artifacts / "meeting_checkpoint"
if not any((checkpoint / x).is_file() for x in ("model.safetensors", "pytorch_model.bin")):
    missing.append("artifacts/meeting_checkpoint/model.safetensors (or pytorch_model.bin)")
if not any((checkpoint / x).is_file() for x in ("tokenizer.json", "vocab.txt")):
    missing.append("artifacts/meeting_checkpoint/tokenizer.json (or vocab.txt)")
if missing:
    sys.exit("Missing required files:\n" + "\n".join(missing))
rows = [json.loads(s) for s in (artifacts / "checked_pairs.jsonl").read_text(encoding="utf-8").splitlines() if s.strip()]
if len(rows) < 60:
    sys.exit("Too few checked pairs.")
metrics = json.loads((artifacts / "meeting_metrics.json").read_text(encoding="utf-8"))
if metrics["fine_tuned"]["macro_f1"] <= metrics["initial"]["macro_f1"]:
    print("Note: trained model did not improve public Macro-F1; retain actual result.")
print("Running automated checks...", flush=True)
proc = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"], cwd=root, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
(artifacts / "final_tests.log").write_text(proc.stdout, encoding="utf-8")
print(proc.stdout)
if proc.returncode:
    sys.exit("Tests failed. Do not submit until fixed.")
packages = []
for package in ("fastapi","uvicorn","python-multipart","PyMuPDF","numpy","scipy","scikit-learn","joblib","psutil","httpx","torch","transformers","sentencepiece"):
    try:
        packages.append(f"{package}=={version(package)}")
    except PackageNotFoundError:
        packages.append(f"{package}: not installed")
(artifacts / "environment_versions.txt").write_text("Python "+sys.version+"\n"+"\n".join(packages)+"\n", encoding="utf-8")
files = {root / f for f in required}
files.update((root / "src").rglob("*.py"))
files.update((root / "tests").rglob("*.py"))
files.add(Path(__file__).resolve())
files.update([artifacts / "final_tests.log", artifacts / "environment_versions.txt"])
# Include only standard model files; never include .venv, original data or HF cache.
for name in ("model.safetensors","pytorch_model.bin","tokenizer.json","vocab.txt","tokenizer_config.json","special_tokens_map.json","added_tokens.json","generation_config.json"):
    file = checkpoint / name
    if file.is_file():
        files.add(file)
# Include project-produced logs, if available.
for name in ("prepare.log","research.log","reranker.log","full_tests.log","research_tests.log","foundation_tests.log"):
    file = artifacts / name
    if file.is_file():
        files.add(file)
temp = out.with_suffix(".zip.tmp")
with ZipFile(temp, "w", ZIP_DEFLATED) as z:
    for path in sorted(files):
        z.write(path, path.relative_to(root).as_posix())
with ZipFile(temp) as z:
    if z.testzip() is not None:
        sys.exit("ZIP validation failed.")
    assert set(required).issubset(z.namelist())
    print("\nIncluded files:", len(z.namelist()))
os.replace(temp, out)
print(f"SUCCESS: {out} ({out.stat().st_size / (1024*1024):.2f} MiB)")
