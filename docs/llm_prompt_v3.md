# LLM triage prompt v3: pre-registration (cycle 4)

Written and committed **before** prompt v3 was run on any split and **before** any engine was run on
`bench/holdout2` (frozen in commit `165ddc1`, `docs/holdout2.md`). holdout2 is run with v3 exactly once
per model; whatever it shows is reported, and no further prompt is tried on it in cycle 4.

## Why a third prompt

* v1 (cycle 2): every finding judged `true_positive` with confidence 1.0 (agreement bias), 0 % FP reduction.
* v2 (cycle 3, `docs/llm_prompt_v2.md`): the model did recognise import lines (`import_or_definition`,
  `false_positive`), but wrote `"fix": ""` instead of an object, so all of these answers failed the schema
  and the fail-safe rule kept the findings: 0 % FP reduction under the pre-registered reading. On other
  safe lines (dev `s02_subprocess_list:3`, holdout `h25_escaped_html:10`) v2 still answered
  `true_positive`, although it named the safe handling (list arguments; `escape()`).
* Supervisor evaluation of Report #3 (21.12.2026): FP reduction ≥ 50 %, patch success ≥ 80 %, more
  accurate explanations.

## Design material

The dev split and the v1/v2 answers on dev **and on the first holdout**. The first holdout has been used
once per prompt and is no longer blind; it is therefore only a secondary result for v3. Nothing from
holdout2 was looked at: no engine output, no model answer.

## What v3 changes (`vulnreview/llm_triage.py`: `SYSTEM_PROMPT_V3`, `VERDICT_SCHEMA_V3`, `FEW_SHOT_V3`)

1. **Attack scenario before the verdict.** After the role, input and safe-handling fields, the model must
   write the concrete attack through the flagged line, or `none` and why. The verdict rule is tied to it:
   `true_positive` needs a concrete scenario (weak settings and APIs that need no attacker input count);
   `false_positive` when there is none. Aim: counter the agreement bias seen in v1 and v2.
2. **Flat fix fields that may be empty** (`fix_description`, `patched_lines`, `new_imports`, all strings):
   the v2 failure (`"fix": ""`) can no longer invalidate a `false_positive` answer.
3. **`new_imports`**: import lines a patch needs (v1/v2 patches that used a new module could not run).
   The patch check inserts them at the top of the file.
4. **Four worked examples from dev** (2 true, 2 false positives): `v01_sqli:4` (true, SQL injection),
   `v03_pickle:1` (false, import line), `s02_subprocess_list:3` (false, list arguments without a shell),
   `v11_insecure_random:3` (true, no attacker input needed). The answers were written by the author.
   These four dev records are therefore not a fair test of v3; dev is a design check only.
5. **Schema-constrained decoding** (Ollama structured outputs, `response_format: json_schema`) with the
   keys in reasoning order. The runner stops before the experiment if the Ollama version does not support it.
6. Extra keys in an answer are ignored; the required keys must be present and valid. An answer that is
   still invalid after one retry keeps the finding (fail-safe rule D19, unchanged).

The user prompt (finding, rules, redacted tool messages, ±8 numbered lines with redaction) is unchanged.

## Runs (`python scripts/run_llm_experiments.py --prompt v3`, one command)

Inputs: `experiments/llm_inputs_c4/` (SAST evidence run named in its `SOURCE.txt`, SHA-256 manifest).
Temperature 0, seed 42, the student's PC (RTX 4060 8 GB).

| Run | Model | Split | Role |
|---|---|---|---|
| `dev_v3_7b` | qwen2.5-coder:7b | dev | design check |
| `holdout2_v3_7b` | 7b | holdout2 | **main result** |
| `holdout2_v3_7b_repeat` | 7b | holdout2 | determinism (same settings again) |
| `holdout_v3_7b` | 7b | holdout | secondary, not blind |
| `securityeval_v3_7b` | 7b | SecurityEval | recall loss on public data |
| `*_v3_14b` (4 runs, no repeat) | qwen2.5-coder:14b | same | larger-model comparison |

## Decision rules fixed now

* **Main result** = holdout2, flow-level truth, policy KEEP-UNSURE, qwen2.5-coder:7b. **O3 is met** if
  false-positive records fall by ≥ 50 % and case recall falls by ≤ 5 percentage points. Sink-level
  numbers and policy STRICT are reported next to it.
* The 14B model is judged by the same rule and reported separately. If only 14B meets O3, the report
  says so and names 14B as the configuration that meets it; the 7B result is not replaced.
* **Baseline**: the non-LLM import-warning filter (D20) is applied to the same records. The LLM is said
  to add value only if it removes more false-positive records than the filter at a recall loss of
  ≤ 5 pp. The combination LLM + filter is reported as well.
* **SecurityEval** has no safe files: only the file-level recall loss is measured. A loss > 5 pp there is
  reported as a failure of v3 even if holdout2 meets O3.
* **Validity**: the share of valid answers is reported; target ≥ 95 %.
* **Patches (O4)**: on holdout2, every `true_positive` verdict on a true-positive record is checked by
  (1) applying the patch and `new_imports`, (2) `py_compile`, (3) re-scan with Bandit and Semgrep (the
  finding is gone and no new finding appears), (4) the behaviour test of the case
  (`tests/behaviour/`), written before the run. O4 is met if ≥ 80 % pass (1)–(3); the share that also
  passes (4) is reported next to it.
* **Explanations**: the automatic checks of cycle 3 (flagged line named, all named lines inside the
  shown code) and the author's 0–2 rating on the same four criteria (single rater) for holdout2.
* If holdout2 has fewer than 10 false-positive records at flow level, the reduction is still computed and
  reported with its count.
* v1 and v2 results stay in the report unchanged; v3 does not replace them.

> **[Correction] 22.12.2026.** The worked examples and this prompt were written with the AI assistant Claude. Besides the runs listed above, v3 saw 6 holdout2 findings in CI run 50803915755 and 2 in the set-up check on the student's PC (both before the formal run), and 8 in demo run 50907765834 (after it). Prompt, labels and decision rules were not changed after 3052bd4.
