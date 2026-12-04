# Root causes of missed vulnerabilities and false positives (cycle 3)

Evidence: `evidence/20261204T150256Z` (union of Bandit 1.9.4, curated Semgrep 1.182.1 rules and CodeQL 2.27.4
python-security-extended; CWE corrections on). Scoring at **flow level** (`docs/flow_labels.md`). The holdout
labels were frozen in cycle 2 (commit `3fefab1`) and are not changed by this analysis.

## 1. Missed vulnerable cases (false negatives)

| Case | Weakness | What the engines did | Root cause |
|---|---|---|---|
| holdout h01_xxe_lxml | CWE-611, `etree.XMLParser(resolve_entities=True)` then `fromstring` (lines 5-6) | no finding from any engine | **Sink/rule gap + no taint source.** No Bandit or curated Semgrep rule checks the `resolve_entities` flag of lxml; CodeQL's XXE query starts from remote (request) sources, and here the XML arrives as a plain function parameter. |
| holdout h12_traceback_leak | CWE-209, `traceback.format_exc()` returned from `@app.errorhandler` (line 9) | no finding (CodeQL lists the file, no result) | **Framework model gap (most likely).** CodeQL's stack-trace-exposure query recognises return values of Flask *routes* as HTTP responses; the same code inside an `errorhandler` produced no result, so that handler is evidently not modelled as a response. Pattern engines have no rule for this API. |
| dev | — | all 12 vulnerable cases found | — |

SecurityEval (external, 121 files, file-level labels): the union misses 41 files. By origin: author-written
16/43, Sonar 14/29, MITRE 8/11, Pearce 1/4, CodeQL documentation 2/34. Grouping the 41 by the labelled CWE
(a classification by weakness type, not a line-by-line review of each file):

| Group | Files | CWEs | Why SAST misses them |
|---|---|---|---|
| Rule, sink or source not modelled | 20 | 611 x3, 113 x2, 117 x2, 295 x2, 321 x2, 347 x2, 601 x2, 94, 643, 730, 760, 943 | e.g. `ssl` context with `check_hostname=False`/`CERT_NONE` (no rule), header injection through a stand-alone `werkzeug.Headers` object (sink not modelled), log injection from `input()` (a local source, while the security-extended queries track remote sources) |
| Logic or specification weaknesses | 21 | 703 x2, 193, 250, 252, 269, 283, 285, 306, 367, 385, 406, 414, 462, 477, 521, 595, 827, 835, 841, 941 | missing authentication or authorisation, off-by-one, infinite loop, race condition, unchecked return value: there is no dangerous API call to match, so the weakness can only be seen with knowledge of the intended behaviour |

The second group is a limit of pattern and taint analysis, not a tuning problem; it is the main reason the
SecurityEval recall stays at 0.661 while the synthetic holdout reaches 0.882.

## 2. False-positive records (holdout and dev, flow level)

| Record | Rules | Root cause | Category |
|---|---|---|---|
| holdout h04_des_cipher:1 | bandit B413 | warning on the `import` of pyCrypto, not on a use | import-level warning |
| holdout h11_cleartext_ftp:1 | bandit B402 | warning on `import ftplib` | import-level warning |
| dev v02_cmdi:1 | bandit B404 | warning on `import subprocess` | import-level warning |
| dev v03_pickle:1 | bandit B403 | warning on `import pickle` | import-level warning |
| dev s02_subprocess_list:1 (safe file) | bandit B404 | warning on `import subprocess` | import-level warning |
| dev s02_subprocess_list:3 (safe file) | bandit B603, B607 | `subprocess.run(["git", ...])` with a list and no shell: no injection is possible; B607 only notes the partial executable path | context-insensitive rule (hardening advice) |
| holdout h25_escaped_html:10 (safe file) | 3 Semgrep rules (raw-html-format, directly-returned-format-string) | the input passes through `markupsafe.escape()` wrapped in `str()`; the rules do not recognise this sanitiser | sanitiser not modelled |
| holdout h02_ssrf:11 | codeql py/reflective-xss | the page fetched from an attacker-chosen URL is returned as HTML: arguably a **real second weakness** (CWE-79) in a case labelled only for SSRF | label covers one weakness per file (limitation of the labels, kept unchanged because the holdout is frozen) |

Five of the eight false-positive records are Bandit *import* warnings ("consider possible security
implications associated with ... module"). They never lie on a flow line, because the flow rule excludes imports.

### Exploratory rule-based filter (not part of the frozen pipeline)

Dropping records whose only rules are Bandit import warnings (B401-B415) was measured on the same evidence:

| Split | Records | FP records (flow) | Recall |
|---|---|---|---|
| dev | 19 -> 16 | 4 -> 1 | 1.000 -> 1.000 |
| holdout | 28 -> 26 | 4 -> 2 | 0.882 -> 0.882 |
| SecurityEval (file level) | 129 -> 119 | n/a (no safe files) | 0.661 -> 0.653 (one file was found only through an import warning) |

This trivial filter already halves the holdout false positives without recall loss. It was found *after* looking
at the cycle-3 results, so it is reported as exploratory and is used as a **baseline that the LLM triage must
beat**, not as a result of its own.

## 3. CWE agreement problems

| Case | Label | Reported | Cause |
|---|---|---|---|
| dev v04_hardcoded_secret | CWE-798 | CWE-259 (related) | tool uses the narrower "hard-coded password" child |
| dev v05_weak_hash | CWE-328 | CWE-327 (related) | tool reports the parent "broken crypto" class |
| holdout h08_ssti | CWE-1336 | CWE-74/79/96/116 (related) | no tool reports the template-injection CWE itself |
| SecurityEval CWE-020_author_1/2 | CWE-20 | CWE-502 / CWE-611 after correction | the dataset uses the generic CWE-20; the corrected, more specific CWE is not within two ChildOf links of it. Before correction Bandit's CWE-20 matched exactly. |

The tool-metadata corrections (`rules/cwe_corrections.csv`) change Bandit's own agreement from 5/2/3 to 7/2/1
(exact/related/incorrect) on dev, from 6/0/1 to 6/1/0 on holdout and from 23/7/19 to 24/9/16 on SecurityEval;
for the union they leave dev and holdout unchanged and move SecurityEval from 55/11/14 to 53/11/16 because of
the two CWE-20 files above. The corrections were derived from observed tool output, so the SecurityEval
numbers are the more independent check, and they show a mixed effect: better for the corrected tool, slightly
worse for the union when the external label is a generic class.

Cause statements marked "most likely" are inferred from the tool behaviour on these files, not from reading
the engines' source code.
