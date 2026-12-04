# LLM triage: logging, privacy and evaluation protocol

Status: protocol defined and logging/privacy code implemented in cycle 2 (`vulnreview/llm_triage.py`).
Cycle 3 (Report #3): privacy strengthened, experiment plan fixed and run locally with
`scripts/run_llm_experiments.py`; analysed with `scripts/analyse_llm_results.py`. Changes against the
cycle-2 text are marked **[C3]**.

## What the model sees and returns

Input: one merged finding (tools, rule IDs, candidate CWEs, tool messages) and +/-8 source lines around
the flagged line. Output: one JSON object validated against `VERDICT_SCHEMA`:
`verdict` (true_positive / false_positive / uncertain), `confidence`, `cwe`, `explanation`,
`fix {description, patched_lines}`. Invalid output is logged and retried once, never repaired.

## Logging (one JSONL line per call, `llm_logs/`)

Timestamp, run id, attempt, finding, backend, endpoint, model name, **model digest** (Ollama), parameters
(**temperature 0, seed 42** by default), full system and user prompt, prompt SHA-256, raw response,
parsed verdict, validity, error, latency.

## Privacy

**[C3] What leaves the scanner.** Only the finding metadata and at most +/-8 lines around the flagged
line are sent, never a whole file; only `.py` files under 256 KB are read. Before sending, string
literals that look like secrets are replaced by `<REDACTED-SECRET len=n>` (variables, keys or
arguments named like password/secret/token/api_key/credential/auth; known token formats such as
AWS `AKIA...`, GitHub `ghp_...`, `sk-...`, Slack `xox?-`, PEM private-key headers; any literal of
20+ characters without spaces and Shannon entropy > 4 bits/char). The placeholder keeps the fact
that a literal is there, so a hard-coded-credential finding can still be judged. The number of
redactions is logged per call. `--dry-run` writes the exact prompts to the log without calling a
model, so a user can inspect what would be sent. The experiment itself uses only a local model
(Ollama on the author's PC), so no code leaves the machine.

The default endpoint is a local Ollama server. A non-local endpoint is refused unless `--allow-hosted`
is given **and** every finding comes from `dev/`, `holdout/` or `securityeval/` (synthetic or public
code). Hosted models are used only for comparison runs.

## How the LLM layer will be evaluated

| Aspect | Measure | Target (objective) |
|---|---|---|
| Triage | Treat each verdict as a classifier over merged records, ground truth from the line-level labels: precision, recall, F1 of the records kept as `true_positive`; reduction of false-positive records vs. the SAST union; recall loss. `uncertain` counts as kept. | >= 50 % fewer false positives, <= 5 pp recall loss (O3) |
| Stability | Re-run with the same seed: share of identical verdicts; re-run with renamed identifiers (semantic-preserving): share of unchanged verdicts. | reported |
| CWE | exact / related / incorrect agreement of the model's `cwe` with the label (`cwe.agreement`). | reported vs. SAST baseline |
| Explanation | **[C3]** (a) automatic checks against the prompt: a line is named, named lines are inside the shown range, the flagged line is named, code quoted in back-ticks exists, the CWE in the text equals the `cwe` field; (b) one rater (the author) scores each holdout explanation 0-2 on: correct CWE/weakness; real source and sink lines; nothing invented; fix plausible (`analysis/explanation_rating.xlsx`). The planned second rater was not available, so no inter-rater kappa is reported (disclosed). (c) consistency: three sampled runs (temperature 0.7, seeds 1-3): verdict/CWE agreement and word-overlap of the explanations. | mean >= 1.5 |
| Patch | Apply `patched_lines`; check (1) the file still compiles (`py_compile`), (2) the original finding disappears on re-scan with all engines, (3) no new finding appears, (4) a reviewer confirms behaviour is preserved. | >= 80 % pass (1)-(3) (O4) |

Development (prompt wording) uses the dev split only; reported results use the holdout and SecurityEval splits.

## [C3] Experiment plan (fixed before the first real run)

| Run | Input | Temperature / seed | Purpose |
|---|---|---|---|
| dev_t0_s42 | merged dev findings | 0 / 42 | development split, reported separately |
| holdout_t0_s42 | merged holdout findings | 0 / 42 | **main result** (O3 triage, CWE, explanations, patches) |
| holdout_t0_s42_repeat | same | 0 / 42 | determinism of identical settings |
| holdout_renamed_t0_s42 | holdout with identifiers renamed (`scripts/make_renamed_variants.py`) | 0 / 42 | does the verdict depend on suggestive names? |
| securityeval_t0_s42 | merged SecurityEval findings | 0 / 42 | external set; file-level labels and no safe files, so only recall loss is measurable there |
| holdout_t07_s1..s3 | holdout | 0.7 / 1, 2, 3 | consistency of verdicts and explanations under sampling |
| label_opinion | the 44 dev + holdout files, blind | 0 / 42 | supplementary model second opinion on the labels (**not** a human review) |

Model: `qwen2.5-coder:7b` through Ollama on the author's PC (RTX 4060 8 GB); the digest, Ollama version,
quantisation and GPU are recorded in `env.json`. Inputs are pinned by `experiments/llm_inputs/MANIFEST.sha256`
(the run refuses to start if any input differs). Truth of each record is taken from the flow-level labels
(primary) and the sink-level labels. Two filter policies are reported: KEEP-UNSURE (primary; drop only
`false_positive`, an invalid answer keeps the record) and STRICT (keep only `true_positive`).

Known limitation: the holdout has few false-positive records (single digits at flow level), so the FP
reduction has a wide interval; dev and SecurityEval are reported next to it, never pooled into the main result.
