"""Analyse an LLM experiment folder written by scripts/run_llm_experiments.py.

  python scripts/analyse_llm_results.py evidence/llm-<id> [--patch-engines bandit semgrep]

Writes <folder>/analysis/: llm_analysis.json (all numbers), llm_analysis.md (readable summary),
explanation_rating.xlsx (sheet for the human rating of explanations), patches/ (patched files).

Definitions (docs/llm_protocol.md):
* Ground truth of a merged record comes from the labels (flow level = primary; sink level also
  given): tp / off (other line of a vulnerable file) / safe (record in a safe file).
  A false-positive record is an 'off' or 'safe' record.
* Filter policy KEEP-UNSURE (primary): drop records the model calls false_positive; keep
  true_positive and uncertain; an invalid answer keeps the record (fail-safe).
  Policy STRICT: keep only true_positive.
  Baseline IMPORT_FILTER (no LLM): drop records whose only rules are Bandit import warnings;
  and the combination of KEEP-UNSURE with that filter.
* O3 target: >= 50 % fewer false-positive records and <= 5 pp loss of case recall.
"""
from __future__ import annotations

import argparse
import json
import py_compile
import re
import statistics
import subprocess
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from vulnreview import cwe as cwelib  # noqa: E402
from vulnreview.evaluate import evaluate, load_labels, record_truth, wilson  # noqa: E402
from vulnreview.llm_triage import patch_of, resolve_source  # noqa: E402

LABELS = {"dev": ROOT / "bench/dev/labels_dev.csv", "holdout": ROOT / "bench/holdout/labels_holdout.csv",
          "holdout_renamed": ROOT / "bench/holdout_renamed/labels_holdout_renamed.csv",
          "holdout2": ROOT / "bench/holdout2/labels_holdout2.csv",
          "securityeval": ROOT / "datasets/securityeval/labels_securityeval.csv"}


def final_calls(path: Path) -> list[dict]:
    """Last attempt per finding (a valid first attempt, or the retry)."""
    rows = [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]
    last = {}
    for r in rows:
        last[key_of(r)] = r
    return list(last.values()), rows


def key_of(rec_or_call: dict) -> tuple[str, int, tuple]:
    """A merged record is identified by file, line AND its CWE set (one line can carry several
    records with unrelated CWEs, e.g. dev/vuln/v12 line 4)."""
    f = rec_or_call["finding"] if "finding" in rec_or_call else rec_or_call
    return f["file"], f["line"], tuple(sorted(f["cwes"]))


def fl(rec_or_call: dict) -> tuple[str, int]:
    f = rec_or_call["finding"] if "finding" in rec_or_call else rec_or_call
    return f["file"], f["line"]


IMPORT_ONLY = re.compile(r"bandit:B4(0\d|1[0-5])$")


def import_only(rec: dict) -> bool:
    """Record whose only rules are Bandit import warnings (exploratory baseline, docs/root_cause_analysis.md)."""
    return all(IMPORT_ONLY.match(r) for r in rec.get("rules", []))


def keep(verdict: str | None, policy: str, rec: dict | None = None) -> bool:
    if policy == "import_filter":          # non-LLM baseline the LLM has to beat
        return not import_only(rec)
    if policy == "keep_unsure_plus_import_filter":
        return verdict != "false_positive" and not import_only(rec)
    if policy == "strict":
        return verdict == "true_positive"
    return verdict != "false_positive"


def triage_metrics(split: str, calls: list[dict], records: list[dict]) -> dict:
    verdict = {key_of(c): (c["parsed"] or {}).get("verdict") for c in calls}
    out = {}
    for level in (("flow", "sink") if split != "securityeval" else ("file",)):
        labels = load_labels(LABELS[split], mode="flow" if level == "flow" else "sink")
        truth = record_truth(records, labels)
        base = evaluate(records, labels)
        fp_before = sum(t["truth"] in ("off", "safe") for t in truth)
        tp_before = sum(t["truth"] == "tp" for t in truth)
        res = {"records": len(records), "tp_records": tp_before, "fp_records": fp_before,
               "recall_before": base["recall"] if level != "file" else base["file_level"]["recall"],
               "cwe_agreement_before": base["cwe_agreement"]}
        # confusion of the verdicts against the record truth
        conf = Counter((t["truth"], verdict.get(key_of(t)) or "invalid") for t in truth)
        res["verdict_by_truth"] = {f"{a}|{b}": n for (a, b), n in sorted(conf.items())}
        for policy in ("keep_unsure", "strict", "import_filter", "keep_unsure_plus_import_filter"):
            # keep_unsure: invalid answers keep the record; strict: only true_positive is kept
            kept = [r for r in records if keep(verdict.get(key_of(r)), policy, r)]
            after = evaluate(kept, labels)
            tk = record_truth(kept, labels)
            fp_after = sum(t["truth"] in ("off", "safe") for t in tk)
            rb = res["recall_before"][0]
            ra = (after["recall"] if level != "file" else after["file_level"]["recall"])
            res[policy] = {
                "records_kept": len(kept), "tp_kept": sum(t["truth"] == "tp" for t in tk), "fp_kept": fp_after,
                "fp_reduction": round(1 - fp_after / fp_before, 3) if fp_before else None,
                "recall_after": ra, "recall_loss_pp": round((rb - ra[0]) * 100, 1),
                "o3_met": (fp_before > 0 and (1 - fp_after / fp_before) >= 0.5 and (rb - ra[0]) * 100 <= 5.0)
                if level != "file" else None,
                "cases_lost": sorted(set(c["case"] for c in base["per_case"] if c["detected"] and c["label"] == "vulnerable")
                                     - set(c["case"] for c in after["per_case"] if c["detected"])),
            }
        out[level] = res
    return out


def llm_cwe_agreement(split: str, calls: list[dict], records: list[dict]) -> dict:
    """CWE named by the model vs. the label, per detected vulnerable case (records on labelled lines)."""
    mode = "flow" if split != "securityeval" else "sink"
    labels = load_labels(LABELS[split], mode=mode)
    truth = {(t["file"], t["line"]): t for t in record_truth(records, labels)}
    by_case_llm, by_case_tool = defaultdict(set), defaultdict(set)
    case_cwe = {l["case_id"]: l["cwe"] for l in labels}
    for c in calls:
        t = truth.get(fl(c))
        if t and t["truth"] == "tp" and c["parsed"]:
            by_case_llm[t["case"]].add(cwelib.norm(c["parsed"]["cwe"]))
            by_case_tool[t["case"]].update(t["cwes"])
    llm, tool = Counter(), Counter()
    for case, cands in by_case_llm.items():
        llm[cwelib.agreement(case_cwe[case], sorted(cands))] += 1
        tool[cwelib.agreement(case_cwe[case], sorted(by_case_tool[case]))] += 1
    return {"cases": len(by_case_llm), "llm": dict(llm), "tools_same_cases": dict(tool)}


def compare_runs(a: list[dict], b: list[dict], rename: tuple[str, str] | None = None) -> dict:
    def k(c):
        f, ln, cw = key_of(c)
        if rename:
            f = f.replace(rename[1] + "/", rename[0] + "/", 1)
        return f, ln, cw
    va = {k(c): c for c in a}
    vb = {k(c): c for c in b}
    common = sorted(set(va) & set(vb))
    same_v = sum((va[x]["parsed"] or {}).get("verdict") == (vb[x]["parsed"] or {}).get("verdict") for x in common)
    same_c = sum((va[x]["parsed"] or {}).get("cwe") == (vb[x]["parsed"] or {}).get("cwe") for x in common)
    same_raw = sum(va[x]["raw_response"] == vb[x]["raw_response"] for x in common)
    flips = [{"finding": f"{x[0]}:{x[1]}", "a": (va[x]["parsed"] or {}).get("verdict"),
              "b": (vb[x]["parsed"] or {}).get("verdict")} for x in common
             if (va[x]["parsed"] or {}).get("verdict") != (vb[x]["parsed"] or {}).get("verdict")]
    return {"common": len(common), "only_a": len(set(va) - set(vb)), "only_b": len(set(vb) - set(va)),
            "same_verdict": wilson(same_v, len(common)), "same_cwe": wilson(same_c, len(common)),
            "identical_raw_response": wilson(same_raw, len(common)), "verdict_changes": flips}


def sampled_consistency(runs: list[list[dict]]) -> dict:
    maps = [{key_of(c): c for c in r} for r in runs]
    common = set.intersection(*(set(m) for m in maps))
    all_same_v = sum(len({(m[x]["parsed"] or {}).get("verdict") for m in maps}) == 1 for x in common)
    all_same_c = sum(len({(m[x]["parsed"] or {}).get("cwe") for m in maps}) == 1 for x in common)
    # lexical similarity of the explanations (Jaccard on word sets), mean over pairs
    sims = []
    for x in common:
        ws = [set(re.findall(r"[a-z_]+", ((m[x]["parsed"] or {}).get("explanation") or "").lower())) for m in maps]
        for i in range(len(ws)):
            for j in range(i + 1, len(ws)):
                if ws[i] | ws[j]:
                    sims.append(len(ws[i] & ws[j]) / len(ws[i] | ws[j]))
    return {"runs": len(runs), "common": len(common), "all_same_verdict": wilson(all_same_v, len(common)),
            "all_same_cwe": wilson(all_same_c, len(common)),
            "explanation_jaccard_mean": round(statistics.mean(sims), 3) if sims else None}


def explanation_checks(calls: list[dict]) -> dict:
    """Automatic, conservative checks of each explanation against the prompt it answered."""
    rows = []
    for c in calls:
        p = c["parsed"]
        if not p:
            continue
        m = re.search(r"Code \(lines (\d+)-(\d+)", c["user_prompt"])
        lo, hi = (int(m.group(1)), int(m.group(2))) if m else (0, 10**6)
        code = c["user_prompt"].split("marks the flagged line):", 1)[-1]
        exp = p["explanation"]
        nums = [int(n) for n in re.findall(r"\blines?\s+(\d+)", exp, re.I)]
        nums += [int(n) for n in re.findall(r"\blines?\s+\d+\s*(?:and|,|-|to)\s*(\d+)", exp, re.I)]
        idents = set(re.findall(r"`([^`]{2,60})`", exp))
        rows.append({
            "finding": f"{c['finding']['file']}:{c['finding']['line']}",
            "names_a_line": bool(nums),
            "lines_in_shown_range": all(lo <= n <= hi for n in nums),
            "mentions_flagged_line": c["finding"]["line"] in nums,
            "quoted_code_exists": all(i.split("(")[0].strip() in code for i in idents) if idents else None,
            "cwe_in_text_matches_field": (re.findall(r"CWE-\d+", exp) or [p["cwe"]])[0] == p["cwe"],
        })
    agg = {k: wilson(sum(bool(r[k]) for r in rows if r[k] is not None), sum(r[k] is not None for r in rows))
           for k in ("names_a_line", "lines_in_shown_range", "mentions_flagged_line", "quoted_code_exists",
                     "cwe_in_text_matches_field")}
    return {"n": len(rows), "rates": agg, "rows": rows}


def apply_patch(src: Path, line: int, patched: str, new_imports: str = "") -> str:
    """Replace the flagged line by the patch (re-indented to the flagged line); prompt v3 import lines
    (new_imports) are inserted at the top of the file."""
    lines = src.read_text(encoding="utf-8").splitlines()
    indent = re.match(r"\s*", lines[line - 1]).group(0)
    new = patched.strip("\n").splitlines()
    if new:
        base = min((len(l) - len(l.lstrip()) for l in new if l.strip()), default=0)
        new = [indent + l[base:] if l.strip() else "" for l in new]
    imports = [l.strip() for l in new_imports.splitlines() if l.strip()]
    return "\n".join(imports + lines[: line - 1] + new + lines[line:]) + "\n"


def behaviour(case: str, path: Path) -> dict:
    """Patch check step (4), cycle 4: tests/behaviour/run_case.py in its own process (holdout2 only)."""
    r = subprocess.run([sys.executable, "-m", "tests.behaviour.run_case", case, str(path)], cwd=ROOT,
                       capture_output=True, text=True, timeout=120)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except (IndexError, json.JSONDecodeError):
        return {"case": case, "functional": False, "secure": False, "detail": (r.stderr or "no output")[-300:]}


def scan(path: Path, engines: list[str], tmp: Path) -> list[tuple[str, str, int]]:
    from vulnreview import adapters as ad
    out = []
    d = tmp / "scan"
    if d.exists():
        import shutil
        shutil.rmtree(d)
    (d / "t").mkdir(parents=True)
    (d / "t" / path.name).write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
    for e in engines:
        if e == "bandit":
            rr = ad.run_bandit(d / "t", d, "t")
        elif e == "semgrep":
            rr = ad.run_semgrep(d / "t", ROOT / "rules/semgrep-python-security.yaml", d, "t")
        else:
            continue
        out += [(f.tool, f.rule_id, f.line) for f in rr.findings]
    return out


def patch_eval(calls: list[dict], records: list[dict], split: str, engines: list[str], outdir: Path) -> dict:
    labels = load_labels(LABELS[split], mode="flow")
    truth = {(t["file"], t["line"]): t for t in record_truth(records, labels)}
    rows = []
    tmp = Path(tempfile.mkdtemp())
    for c in calls:
        t = truth.get(fl(c))
        p = c["parsed"]
        if not (t and t["truth"] == "tp" and p and p["verdict"] == "true_positive"):
            continue
        src = resolve_source(c["finding"]["file"])
        fix, new_imports = patch_of(p)
        row = {"finding": f"{c['finding']['file']}:{c['finding']['line']}", "has_patch": bool(fix.strip())}
        if fix.strip():
            patched = apply_patch(src, c["finding"]["line"], fix, new_imports)
            cw = "-".join(x.split("-")[1] for x in c["finding"].get("cwes", [])[:1])     # several findings can share a line
            dst = outdir / f"{c['finding']['file'].replace('/', '__')}__L{c['finding']['line']}__CWE{cw}.py"
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_text(patched, encoding="utf-8")
            try:
                py_compile.compile(str(dst), doraise=True)
                row["compiles"] = True
            except py_compile.PyCompileError as e:
                row["compiles"], row["compile_error"] = False, str(e)[:200]
            if row["compiles"]:
                before = scan(src, engines, tmp)
                after = scan(dst, engines, tmp)
                rules_here = {r.split(":", 1)[1] for r in t.get("rules", []) if ":" in r}
                row["original_finding_gone"] = not any(rid in rules_here for _, rid, _ in after)
                row["new_findings"] = sorted({f"{tl}:{rid}" for tl, rid, _ in after}
                                             - {f"{tl}:{rid}" for tl, rid, _ in before})
                row["passes_1_to_3"] = row["original_finding_gone"] and not row["new_findings"]
                if split == "holdout2":
                    case = t.get("case") or Path(c["finding"]["file"]).stem
                    row["behaviour"] = behaviour(case, dst)
                    row["passes_1_to_4"] = row["passes_1_to_3"] and row["behaviour"]["functional"] \
                        and row["behaviour"]["secure"]
        rows.append(row)
    n = len(rows)
    return {"engines": engines, "n_true_positive_verdicts_on_tp_records": n,
            "with_patch": sum(r["has_patch"] for r in rows),
            "compiles": wilson(sum(bool(r.get("compiles")) for r in rows), n),
            "passes_1_to_3": wilson(sum(bool(r.get("passes_1_to_3")) for r in rows), n),
            "o4_met": n > 0 and sum(bool(r.get("passes_1_to_3")) for r in rows) / n >= 0.8,
            "passes_1_to_4": wilson(sum(bool(r.get("passes_1_to_4")) for r in rows), n) if split == "holdout2" else None,
            "rows": rows}


def label_opinion(path: Path) -> dict:
    calls, _ = [], None
    last = {}
    for l in path.read_text(encoding="utf-8").splitlines():
        r = json.loads(l)
        last[r["case_id"]] = r
    labels = {}
    for s in ("dev", "holdout"):
        for l in load_labels(LABELS[s], mode="flow"):
            labels[l["case_id"]] = l
    pairs, rows = [], []
    for cid, r in sorted(last.items()):
        lab = labels[cid]
        p = r["parsed"]
        if not p:
            rows.append({"case": cid, "author": lab["label"], "model": "INVALID"})
            continue
        pairs.append((lab["label"], p["label"]))
        ag = cwelib.agreement(lab["cwe"], [cwelib.norm(p["cwe"])]) if lab["label"] == "vulnerable" and p["cwe"] != "none" else None
        ov = len(set(p["lines"]) & lab["lines"]) if lab["label"] == "vulnerable" else None
        rows.append({"case": cid, "author": lab["label"], "model": p["label"], "author_cwe": lab["cwe"],
                     "model_cwe": p["cwe"], "cwe_agreement": ag, "author_lines": sorted(lab["lines"]),
                     "model_lines": p["lines"], "line_overlap": ov, "explanation": p["explanation"]})
    n = len(pairs)
    po = sum(a == b for a, b in pairs) / n if n else float("nan")
    pa = Counter(a for a, _ in pairs)
    pb = Counter(b for _, b in pairs)
    pe = sum(pa[k] * pb[k] for k in ("vulnerable", "safe")) / (n * n) if n else float("nan")
    kappa = round((po - pe) / (1 - pe), 3) if n and pe < 1 else None
    dis = [r for r in rows if r.get("model") != r["author"] or r.get("cwe_agreement") == "incorrect"]
    return {"n": len(rows), "valid": n, "agreement": round(po, 3), "cohen_kappa": kappa,
            "cwe_agreement": dict(Counter(r.get("cwe_agreement") for r in rows if r.get("cwe_agreement"))),
            "disagreements": dis, "rows": rows,
            "note": "Model second opinion, NOT an independent human review; disagreements are re-checked by hand."}


def fix_text(p: dict) -> str:
    patched, imports = patch_of(p)
    desc = p.get("fix_description") if "fix_description" in p else (p.get("fix") or {}).get("description", "")
    return f"{desc}\n{imports + chr(10) if imports else ''}{patched}"


def rating_sheet(calls: list[dict], records: list[dict], split: str, path: Path) -> int:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font
    labels = load_labels(LABELS[split], mode="flow")
    truth = {(t["file"], t["line"]): t for t in record_truth(records, labels)}
    wb = Workbook()
    ws = wb.active
    ws.title = "rate"
    head = ["#", "finding", "truth", "verdict", "model CWE", "code shown", "explanation",
            "C1 correct CWE / weakness (0-2)", "C2 names real source+sink lines (0-2)",
            "C3 nothing invented (0-2)", "fix plausible (0-2)", "note"]
    ws.append(head)
    for c in ws[1]:
        c.font = Font(bold=True)
    n = 0
    for c in calls:
        if not c["parsed"]:
            continue
        n += 1
        code = c["user_prompt"].split("marks the flagged line):", 1)[-1].strip("\n")
        t = truth.get(fl(c), {})
        ws.append([n, f"{c['finding']['file']}:{c['finding']['line']}", t.get("truth", "?"), c["parsed"]["verdict"],
                   c["parsed"]["cwe"], code, c["parsed"]["explanation"] + "\n\nFIX: " + fix_text(c["parsed"]),
                   None, None, None, None, None])
    for col, w in zip("ABCDEFGHIJKL", (4, 34, 7, 13, 10, 70, 60, 12, 12, 12, 12, 25)):
        ws.column_dimensions[col].width = w
    for row in ws.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = Alignment(wrap_text=True, vertical="top")
    g = wb.create_sheet("guide")
    for line in ["Rate each explanation without looking at the other runs.",
                 "C1: 2 = names the right weakness/CWE, 1 = related, 0 = wrong.",
                 "C2: 2 = names the real source and sink lines, 1 = only one of them, 0 = none or wrong lines.",
                 "C3: 2 = every API, variable and line mentioned exists in the code shown, 1 = minor slip, 0 = invents code.",
                 "Fix: 2 = removes the weakness and keeps behaviour, 1 = partly, 0 = wrong / no fix.",
                 "Single rater (the author): no inter-rater agreement can be computed; this is disclosed in the report."]:
        g.append([line])
    g.column_dimensions["A"].width = 120
    wb.save(path)
    return n


def summary_runs(folder: Path) -> list[dict]:
    return [r for r in json.loads((folder / "summary.json").read_text(encoding="utf-8"))["runs"].values()
            if isinstance(r, dict)]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("folder", type=Path)
    ap.add_argument("--patch-engines", nargs="+", default=["bandit", "semgrep"])
    ap.add_argument("--compare-v1", type=Path, help="v1 evidence folder, to compare verdicts with a v2 run")
    a = ap.parse_args()
    logs = a.folder / "logs"
    out = a.folder / "analysis"
    out.mkdir(exist_ok=True)
    pv = {r.get("prompt_version") for r in summary_runs(a.folder)}
    inputs = ROOT / ("experiments/llm_inputs_c4" if "v3" in pv else "experiments/llm_inputs")
    summary = json.loads((a.folder / "summary.json").read_text(encoding="utf-8"))
    env = json.loads((a.folder / "env.json").read_text(encoding="utf-8"))
    res = {"model": env.get("model"), "model_digest": env.get("model_digest"), "ollama": env.get("ollama_version"),
           "gpu": env.get("gpu"), "platform": env.get("platform"), "repo_commit": env.get("repo_commit"), "runs": {}}
    calls, allrows = {}, {}
    for name, s in summary["runs"].items():
        if name == "label_opinion" or not (logs / f"{name}.jsonl").exists():
            continue
        calls[name], allrows[name] = final_calls(logs / f"{name}.jsonl")
        lat = [r["latency_s"] for r in allrows[name] if r["latency_s"]]
        res["runs"][name] = {"split": s["split"], "records": s["records"], "valid_final": sum(bool(c["parsed"]) for c in calls[name]),
                             "invalid_attempts": sum(not r["valid"] for r in allrows[name]),
                             "redactions": s.get("redactions"),
                             "latency_s": {"mean": round(statistics.mean(lat), 2), "median": round(statistics.median(lat), 2),
                                           "max": round(max(lat), 2)} if lat else None,
                             "verdicts": dict(Counter((c["parsed"] or {}).get("verdict", "invalid") for c in calls[name]))}
    rec = {s: json.loads((inputs / f"merged-{s}.json").read_text()) for s in LABELS if (inputs / f"merged-{s}.json").exists()}
    for name in calls:
        sp = res["runs"][name]["split"]
        res["runs"][name]["triage"] = triage_metrics(sp, calls[name], rec[sp])
        res["runs"][name]["cwe"] = llm_cwe_agreement(sp, calls[name], rec[sp])
        res["runs"][name]["explanations_auto"] = {k: v for k, v in explanation_checks(calls[name]).items() if k != "rows"}
    # EXPLORATORY (added after the v2 run, not pre-registered): read the verdict from any answer that is
    # well-formed JSON with a valid 'verdict', even when another field breaks the schema (v2 answers with
    # "fix": "" were rejected although the verdict was stated). Reported next to, never instead of, the
    # pre-registered numbers.
    res["lenient_exploratory"] = {}
    for name in calls:
        sp = res["runs"][name]["split"]
        lc, rescued = [], 0
        for c in calls[name]:
            if c["parsed"] is None:
                try:
                    obj = json.loads(c["raw_response"])
                except (json.JSONDecodeError, TypeError):
                    obj = None
                if isinstance(obj, dict) and obj.get("verdict") in ("true_positive", "false_positive", "uncertain"):
                    c = dict(c, parsed={"verdict": obj["verdict"], "cwe": str(obj.get("cwe", "")),
                                        "explanation": str(obj.get("explanation", ""))})
                    rescued += 1
            lc.append(c)
        if rescued:
            res["lenient_exploratory"][name] = {
                "rescued_answers": rescued,
                "verdicts": dict(Counter((c["parsed"] or {}).get("verdict", "invalid") for c in lc)),
                "triage": triage_metrics(sp, lc, rec[sp])}
    st = {}
    if "holdout_t0_s42" in calls and "holdout_t0_s42_repeat" in calls:
        st["repeat_same_settings"] = compare_runs(calls["holdout_t0_s42"], calls["holdout_t0_s42_repeat"])
    if "holdout_t0_s42" in calls and "holdout_renamed_t0_s42" in calls:
        st["renamed_identifiers"] = compare_runs(calls["holdout_t0_s42"], calls["holdout_renamed_t0_s42"],
                                                 rename=("holdout", "holdout_renamed"))
    for n in calls:     # prompt v3: repeat run of the main split (determinism)
        if n.endswith("_repeat") and n.startswith("holdout2_v3_") and n[: -len("_repeat")] in calls:
            st[f"repeat_{n[: -len('_repeat')]}"] = compare_runs(calls[n[: -len("_repeat")]], calls[n])
    if "holdout_v2_t0_s42" in calls and "holdout_renamed_v2_t0_s42" in calls:
        st["renamed_identifiers_v2"] = compare_runs(calls["holdout_v2_t0_s42"], calls["holdout_renamed_v2_t0_s42"],
                                                    rename=("holdout", "holdout_renamed"))
    if a.compare_v1:   # v1 folder given: verdict changes between the two prompts on the same records
        v1 = a.compare_v1 / "logs"
        for sp in ("dev", "holdout", "securityeval"):
            f1, n2 = v1 / f"{sp}_t0_s42.jsonl", f"{sp}_v2_t0_s42"
            if f1.exists() and n2 in calls:
                st[f"v1_vs_v2_{sp}"] = compare_runs(final_calls(f1)[0], calls[n2])
    samp = [calls[n] for n in ("holdout_t07_s1", "holdout_t07_s2", "holdout_t07_s3") if n in calls]
    if len(samp) >= 2:
        st["sampled_t07"] = sampled_consistency(samp)
    res["stability"] = st
    v3_main = sorted(n for n in calls if n.startswith("holdout2_v3_") and not n.endswith("_repeat"))
    if v3_main:     # prompt v3: patches for every model, explanations and rating sheet for the first (7B)
        res["main_run"] = next((n for n in v3_main if n.endswith("_7b")), v3_main[0])
        res["patches_by_run"] = {n: patch_eval(calls[n], rec["holdout2"], "holdout2", a.patch_engines,
                                               out / "patches" / n) for n in v3_main}
        res["patches"] = res["patches_by_run"][res["main_run"]]
        res["explanations_auto_rows"] = explanation_checks(calls[res["main_run"]])["rows"]
        res["rating_sheet_rows"] = rating_sheet(calls[res["main_run"]], rec["holdout2"], "holdout2",
                                                out / "explanation_rating.xlsx")
    main = None if v3_main else next((n for n in ("holdout_v2_t0_s42", "holdout_t0_s42") if n in calls), None)
    if main:
        res["main_run"] = main
        res["explanations_auto_rows"] = explanation_checks(calls[main])["rows"]
        res["patches"] = patch_eval(calls[main], rec["holdout"], "holdout", a.patch_engines, out / "patches")
        res["rating_sheet_rows"] = rating_sheet(calls[main], rec["holdout"], "holdout",
                                                out / "explanation_rating.xlsx")
    for name in calls:      # v2 only: how the model described the flagged line, by record truth
        if calls[name] and "flagged_line_role" in (calls[name][0]["parsed"] or {}):
            sp = res["runs"][name]["split"]
            mode = "flow" if sp != "securityeval" else "sink"
            tr = {fl(t): t["truth"] for t in record_truth(rec[sp], load_labels(LABELS[sp], mode=mode))}
            cnt = Counter(f"{tr.get(fl(c), '?')}|{(c['parsed'] or {}).get('flagged_line_role')}|"
                          f"{(c['parsed'] or {}).get('untrusted_input')}" for c in calls[name])
            res["runs"][name]["v2_fields_by_truth"] = dict(sorted(cnt.items()))
    if (logs / "label_opinion.jsonl").exists():
        res["label_opinion"] = label_opinion(logs / "label_opinion.jsonl")
    (out / "llm_analysis.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")

    md = [f"# LLM experiment {a.folder.name}", "",
          f"Model {res['model']} (digest {str(res['model_digest'])[:19]}), Ollama {res['ollama']}, GPU {res['gpu']}", "",
          "| run | records | valid | TP/FP/unsure | FP before -> after (flow) | FP reduction | recall before -> after | loss pp | O3 |",
          "|---|---|---|---|---|---|---|---|---|"]
    for name, r in res["runs"].items():
        v = r["verdicts"]
        t = r["triage"].get("flow") or r["triage"].get("file")
        k = t["keep_unsure"]
        md.append(f"| {name} | {r['records']} | {r['valid_final']} | {v.get('true_positive', 0)}/{v.get('false_positive', 0)}/"
                  f"{v.get('uncertain', 0)} | {t['fp_records']} -> {k['fp_kept']} | {k['fp_reduction']} | "
                  f"{t['recall_before'][0]} -> {k['recall_after'][0]} | {k['recall_loss_pp']} | {k['o3_met']} |")
    md += ["", "## Stability", "```", json.dumps({k: {kk: vv for kk, vv in v.items() if kk != 'verdict_changes'}
                                                  for k, v in st.items()}, indent=1), "```"]
    if "patches" in res:
        p = res["patches"]
        md += ["", f"## Patches ({res['main_run']}): {p['n_true_positive_verdicts_on_tp_records']} TP verdicts, compiles "
                   f"{p['compiles']}, pass (1)-(3) {p['passes_1_to_3']}, O4 met {p['o4_met']}"]
    if res["lenient_exploratory"]:
        md += ["", "## EXPLORATORY lenient reading (not pre-registered)", "",
               "| run | rescued | TP/FP/unsure | FP before -> after (flow) | FP reduction | recall loss pp |", "|---|---|---|---|---|---|"]
        for name, r in res["lenient_exploratory"].items():
            v = r["verdicts"]
            t = r["triage"].get("flow") or r["triage"].get("file")
            k = t["keep_unsure"]
            md.append(f"| {name} | {r['rescued_answers']} | {v.get('true_positive', 0)}/{v.get('false_positive', 0)}/"
                      f"{v.get('uncertain', 0)} | {t['fp_records']} -> {k['fp_kept']} | {k['fp_reduction']} | {k['recall_loss_pp']} |")
    if "label_opinion" in res:
        lo = res["label_opinion"]
        md += ["", f"## Label second opinion (model, not human): agreement {lo['agreement']}, kappa {lo['cohen_kappa']}, "
                   f"{len(lo['disagreements'])} disagreements to re-check"]
    (out / "llm_analysis.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
