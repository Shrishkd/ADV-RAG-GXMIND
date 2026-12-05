import json
import argparse
import hashlib
import logging
import os
import platform
import secrets
import statistics
import math
import re
import tempfile
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

from gxp.config import load_settings
from gxp.db.session import session
from gxp.investigate import investigate, citations
from gxp.retrieval import retrieve
from gxp.review import provision
from gxp.runtime import runtime
from gxp.offline import loopback_only
from gxp.seed import seed


def fraction(a,b):
    return f"{a}/{b} ({a/b:.1%})" if b else "0/0 (no observations)"


def calibrate(db, s, uid, cases):
    sample = []
    for c in cases:
        hits = retrieve(db,uid,date.fromisoformat(c["as_of"]),c["input"],s.search,{"purpose":"calibration"})
        sample.append((hits[0]["score"] if hits else 0,c["expect_abstain"]))
    def errors(threshold):
        return sum((score < threshold) != label for score,label in sample)
    options = [0.05,0.15,0.25,0.35,0.45,0.55,0.65,0.75,0.85,0.95]
    best = min(options,key=lambda t:(errors(t), abs(t-.45)))
    return dict(min_top_score=best,min_chunk_score=min(.25,best),min_supporting_chunks=1), errors(best)


def report(rows, services, thresholds, calibration_errors):
    counts = Counter()
    matrices = defaultdict(Counter)
    latency = defaultdict(list)
    for c,fields,e in rows:
        matches = [fields.get(k)==v for k,v in c["extracted"].items()]
        counts.update(fields=sum(matches), field_total=len(matches), exact=all(matches))
        abstained = bool(e["reason"])
        counts.update(abstained=abstained, unanswerable=c["expect_abstain"], tp=abstained and c["expect_abstain"])
        for label,goal in c["triage"].items():
            pred = e["proposal"][label]["value"] if e["proposal"] else "abstained"
            matrices[label][str(goal),str(pred)] += 1
        if c["clauses"]:
            ranked = [f"{h['doc_number']}/v{h['version_label']}/{h['section_path'].split()[0]}" for h in e["hits"]]
            counts["answerable"] += 1
            for k in (5,10):
                counts[f"recall{k}"] += bool(set(ranked[:k]).intersection(c["clauses"]))
            target = c["clauses"][0].rsplit("/",1)[0]
            counts["pit"] += any(x.startswith(target+"/") for x in ranked[:10])
        claims = list(e["sentences"])
        if e["proposal"]:
            claims.extend(p["rationale"] for p in e["proposal"].values())
        for claim in claims:
            tags = re.findall(r"\[C(\d+)\]",claim)
            counts["tags"] += len(tags)
            counts["resolved"] += sum(int(t) in {h["chunk_id"] for h in e["hits"][:5]} for t in tags)
            counts["claims"] += 1
            counts["grounded"] += bool(citations(claim,e["hits"][:5]))
        for stage, duration in e["latency"].items():
            latency[stage].append(duration)
    out = ["# Offline investigation evaluation", "", f"Measured on {platform.platform()} ({platform.machine()}); "
           f"{platform.processor()}, {os.cpu_count()} logical CPUs.", "",
           f"Holdout: {len(rows)} cases. Calibration: 10 separate cases, {calibration_errors} gate errors. "
           "Calibration selected the top-score threshold with the fewest errors on raw intake queries. "
           "The holdout pipeline searches with extracted summaries.", "",f"Thresholds: `{json.dumps(thresholds)}`", "",
           "| Measure | Result |","|---|---|"]
    for name,a,b in [("Extraction fields",counts["fields"],counts["field_total"]),("Extraction exact match",counts["exact"],len(rows)),
        ("Recall@5",counts["recall5"],counts["answerable"]),("Recall@10",counts["recall10"],counts["answerable"]),
        ("Effective version in top 10",counts["pit"],counts["answerable"]),("Citation precision",counts["resolved"],counts["tags"]),
        ("Grounded sentences",counts["grounded"],counts["claims"]),("Abstention precision",counts["tp"],counts["abstained"]),
        ("Abstention recall",counts["tp"],counts["unanswerable"])]:
        out.append(f"| {name} | {fraction(a,b)} |")
    for label,matrix in matrices.items():
        out.extend(["",f"## Triage · {label}","",f"Accuracy {fraction(sum(n for (x,y),n in matrix.items() if x==y),sum(matrix.values()))}",
                    "","| Expected | Proposed | Count |","|---|---|---:|"])
        out.extend(f"| {x} | {y} | {n} |" for (x,y),n in sorted(matrix.items()))
    out.extend(["","## Stage latency","","| Stage | n | p50 seconds | p95 seconds |","|---|---:|---:|---:|"])
    for name,values in latency.items():
        p95 = sorted(values)[math.ceil(.95*len(values))-1]
        out.append(f"| {name} | {len(values)} | {statistics.median(values):.3f} | {p95:.3f} |")
    out.extend(["","## Run identity","",f"Generation parameters: `{json.dumps(services.client.params)}`",""])
    out.extend(f"- {e['id']} · `{e['sha256']}`" for e in [*services.entries.values(),*services.prompts.values()])
    return "\n".join(out)+"\n"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--resume-dir",type=Path,help="Cache completed real cases for interrupted runs")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    settings = load_settings()
    cases = [json.loads(s) for s in Path("data/golden/gxp.jsonl").read_text("utf-8").splitlines()]
    with tempfile.TemporaryDirectory() as work:
        settings.database_path = Path(work)/"eval.sqlite3"
        seed(Path("data"),settings.database_path)
        with session(settings.database_path) as db:
            docs = [r[0] for r in db.execute("SELECT doc_number FROM document")]
            uid = provision(db,"evaluation",secrets.token_urlsafe(32),"investigator",docs)
        with runtime(settings) as s, session(settings.database_path) as db:
            checkpoint = None
            if args.resume_dir:
                key = hashlib.sha256()
                for p in sorted([Path(__file__), Path("data/golden/gxp.jsonl"),settings.registry_path,
                                 settings.thresholds_path,Path("requirements.lock.txt"),
                                 *Path("src/gxp").rglob("*.py"),*Path("prompts").rglob("*.md")]):
                    key.update(p.read_bytes())
                key.update(json.dumps(s.client.params,sort_keys=True).encode())
                key.update((platform.platform()+platform.processor()+str(settings.threads)).encode())
                checkpoint = args.resume_dir/key.hexdigest()
                checkpoint.mkdir(parents=True,exist_ok=True)
            thresholds, errors = calibrate(db,s,uid,[c for c in cases if c["split"]=="calibration"])
            rows = []
            for c in cases:
                if c["split"] == "holdout":
                    cached = checkpoint/(c["id"]+".json") if checkpoint else None
                    if cached and cached.exists():
                        fields, evidence = json.loads(cached.read_text("utf-8"))
                        rows.append((c,fields,evidence))
                        continue
                    print(f"Running {c['id']}",flush=True)
                    _, fields, evidence = investigate(db,uid,c["input"],date.fromisoformat(c["as_of"]),
                                                      s.client,s.search,s.prompts,thresholds)
                    rows.append((c,fields.model_dump(mode="json"),evidence))
                    db.commit()
                    if cached:
                        temp = cached.with_suffix(".tmp")
                        temp.write_text(json.dumps([fields.model_dump(mode="json"),evidence]),encoding="utf-8")
                        temp.replace(cached)
                    print(f"{c['id']} complete ({len(rows)}/40)",flush=True)
            Path("eval/report.md").write_text(report(rows,s,thresholds,errors),encoding="utf-8")
            Path("eval/calibrated_thresholds.json").write_text(json.dumps(thresholds)+"\n",encoding="utf-8")


if __name__ == "__main__":
    with loopback_only():
        main()
