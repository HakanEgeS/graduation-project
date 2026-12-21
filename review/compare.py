"""Compare a filled label-review form with the answer key: label agreement, Cohen's kappa, sink line, CWE relation.
    python review/compare.py <filled form.xlsx> <answer_key.json> <out.json>"""
import json, sys
from pathlib import Path
import openpyxl
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from vulnreview.cwe import agreement  # noqa: E402

form, keyf, outf = sys.argv[1:4]
key = {k["review_id"]: k for k in json.load(open(keyf))}
ws = openpyxl.load_workbook(form)["Form"]
rows = []
for r in ws.iter_rows(min_row=2, values_only=True):
    if not r[0]:
        continue
    k = key[r[0]]
    rv = str(r[1]).strip().lower() == "yes"
    kv = k["label"] == "vulnerable"
    sink = {int(x) for x in str(k["sink_lines"]).split(";") if x}
    line_ok = (not kv) or (r[3] is not None and int(r[3]) in sink)
    cwe_rel = agreement(k["cwe"], [str(r[2]).strip()]) if kv and rv and r[2] else None
    rows.append({"review_id": r[0], "case": k["case"], "key_label": k["label"], "key_cwe": k["cwe"], "key_sink": k["sink_lines"],
                 "reviewer_vulnerable": rv, "reviewer_cwe": r[2], "reviewer_line": r[3], "confidence": r[4],
                 "label_agrees": rv == kv, "line_agrees": line_ok if kv and rv else None, "cwe_relation": cwe_rel})
n = len(rows); a = sum(x["label_agrees"] for x in rows) / n
p_rv = sum(x["reviewer_vulnerable"] for x in rows) / n; p_kv = sum(x["key_label"] == "vulnerable" for x in rows) / n
pe = p_rv * p_kv + (1 - p_rv) * (1 - p_kv)
kappa = (a - pe) / (1 - pe) if pe < 1 else 1.0
vv = [x for x in rows if x["key_label"] == "vulnerable" and x["reviewer_vulnerable"]]
out = {"n": n, "label_agreement": a, "cohen_kappa": round(kappa, 3), "both_vulnerable": len(vv),
       "line_agreement": sum(bool(x["line_agrees"]) for x in vv), "cwe": {r: sum(x["cwe_relation"] == r for x in vv)
                                                                     for r in ("exact", "related", "incorrect")}, "rows": rows}
Path(outf).write_text(json.dumps(out, indent=1, ensure_ascii=False))
print({k: v for k, v in out.items() if k != "rows"})
