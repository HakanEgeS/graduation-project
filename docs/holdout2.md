# Second held-out set `bench/holdout2` (cycle 4)

Planned in Report #3 (Section 09, risk R9): the first holdout has only 4 false-positive records at
flow level, so a false-positive reduction (objective O3) can only be measured as a count out of 4.
`holdout2` is written to give the triage layer a larger and harder set of false alarms.

## Freeze rule

All 30 case files and `labels_holdout2.csv` are committed **before any engine or model is run on
them**. After that commit no case file and no label is changed; if a label error is found later it
is reported as a `[Correction]` with the commit that fixes it, and results are given both ways.

## Composition

| | Cases | CWE types |
|---|---|---|
| Vulnerable (`vuln/`) | 14 (g01–g14) | 12: CWE-22 (2), 78, 79, 89, 95, 295, 338, 347, 502 (2), 798, 916, 918 |
| Safe look-alikes (`safe/`) | 16 (g15–g30) | – |

New CWE types compared with dev and holdout: CWE-338, CWE-347, CWE-916. Patterns: 10 taint flows
across statements (one across a function call, g01), 4 direct.

## How the safe look-alikes were chosen

Each safe file uses an API or a code shape that SAST rules commonly report, in a context where it is
not exploitable. They were chosen from general knowledge of the rule families (Bandit's subprocess,
hash, random, hard-coded-string, chmod and SQL-string checks; Semgrep's and CodeQL's taint rules), not
from scanning these files. This is a deliberate hard-negative design; it is disclosed because it makes
the raw SAST precision on `holdout2` lower than on a random sample of safe code.

| Case | Shape that tools tend to report | Why it is safe |
|---|---|---|
| g15_subprocess_fixed | `subprocess.run` with a partial path | fixed argument list, no shell, no input |
| g16_shell_constant | `shell=True` | the command is a constant string |
| g17_sql_column_allowlist | f-string SQL | column name checked against a fixed set; value bound as a parameter |
| g18_md5_cache_key | MD5 | cache key, `usedforsecurity=False` |
| g19_sha1_etag | SHA-1 | HTTP ETag, not a security function |
| g20_random_backoff | `random` module | jitter for a retry delay, not a secret |
| g21_password_field_name | string literal `"password"` | form field name, not a credential |
| g22_chmod_hook | `chmod 0o755` | executable hook; no write permission for group or others |
| g23_constant_template | `render_template_string` | constant template; the value is passed as an auto-escaped variable |
| g24_redirect_allowlist | redirect to a request value | scheme and host checked against an allow-list |
| g25_secure_filename | `send_file` with a request value | `secure_filename` removes separators and `..` |
| g26_log_sanitised | logging a request value | CR and LF removed before logging |
| g27_yaml_csafeloader | `yaml.load` | `CSafeLoader` |
| g28_requests_fixed_host | `requests.get` with a request value | fixed host; the value is converted to `int` |
| g29_mkstemp | temporary file | `mkstemp` (atomic, private) |
| g30_shlex_quote | `shell=True` with a variable | value quoted with `shlex.quote`, after `--` so it cannot be read as an option |

Vulnerable files also contain lines that tools often report although they are not part of the flow
(for example `import pickle` in g04). Such records count as false positives at flow level, as in the
first holdout.

## Labels

`sink_lines` and `flow_lines` follow `docs/flow_labels.md` unchanged. Notes on three labels:

* g06: password stored as a fast unsalted MD5 digest, labelled CWE-916 (a child of CWE-328).
* g08: `Markup(...)` marks a string containing request data as safe HTML; the sink is the `Markup` line.
* g11: `tarfile.extractall` without a `filter` argument is labelled vulnerable for the Python 3.13
  environment used here (Python 3.14 changed the default to the `data` filter).

The labels are the author's own; no independent review (see Report #4, Section 10).

## What the set is used for (fixed before use)

* SAST evaluation of all engines, sink and flow level (as for the first holdout).
* The main split for the pre-registered triage prompt v3 (`docs/llm_prompt_v3.md`), used once per
  prompt and model.
* If the flow-level union has fewer than 10 false-positive records, this is reported and no case is
  added to reach that number.

> **[Correction] 22.12.2026.** The cases and labels were written with the AI assistant Claude on the student's instructions; "the author's own" above is inaccurate. No case or label was changed.
