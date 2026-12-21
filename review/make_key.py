"""Re-create the answer key of the label review kit by matching each packet case to the benchmark file with the
same code (the original key of fef39e8 was lost). Run only AFTER the reviewer has returned the form.
Its SHA-256 (review/KEY_SHA256.txt) was committed before the kit was sent out."""
import csv, hashlib, json, re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
pk = (ROOT / "review/label_review_packet.md").read_text()
labels = {}
for f in ("bench/dev/labels_dev.csv", "bench/holdout/labels_holdout.csv", "bench/holdout2/labels_holdout2.csv"):
    for r in csv.DictReader(open(ROOT / f)):
        labels[r["path"]] = r
files = {p: (ROOT / "bench" / p).read_text().strip() for p in labels}
key = []
for rid, body in re.findall(r"## (R\d\d)\n\n```python\n(.*?)```", pk, re.S):
    code = "\n".join(re.sub(r"^\s*\d+  ?", "", l, count=1) for l in body.rstrip("\n").split("\n")).strip()
    (hit,) = [p for p, t in files.items() if t == code]
    r = labels[hit]
    key.append({"review_id": rid, "case": r["case_id"], "label": r["label"], "cwe": r["cwe"], "sink_lines": r["sink_lines"]})
blob = json.dumps(key, indent=1, sort_keys=True).encode()
print(hashlib.sha256(blob).hexdigest())
if len(sys.argv) > 1:
    Path(sys.argv[1]).write_bytes(blob)
