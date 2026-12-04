# LLM triage prompt v2: pre-registration (cycle 3)

Written and committed **before** prompt v2 was run on any split. The holdout and SecurityEval are run
with it exactly once; whatever they show is reported, and no further prompt is tried on them in cycle 3.

## Why a second prompt

First real run (`evidence/llm-20261204T172620Z`, qwen2.5-coder:7b, prompt v1 frozen in cycle 2): the
model answered `true_positive` with confidence 1.0 for **every** finding, on every split (dev 19/19,
holdout 28/28, SecurityEval 128/128 valid answers). The triage therefore removed no false positive
(O3 not met). The same pattern is visible on the **dev** split, which is the only split used to design v2:

| Dev record (truth) | v1 answer, in short |
|---|---|
| s02_subprocess_list:1 (safe file, `import subprocess`) | "line 1 uses the subprocess module to execute a command with user input" (the line is an import) |
| s02_subprocess_list:3 (safe file, list arguments, no shell) | "command constructed from user input without sanitisation" (no injection is possible with a list and no shell) |
| v02_cmdi:1, v03_pickle:1 (import lines in vulnerable files) | the model judges the whole snippet, which is vulnerable, not the flagged import line |

Diagnosis: (a) v1 asks whether "it is a real vulnerability in this code", so the model judges the snippet,
not the flagged line; (b) the finding comes from a security tool and the model defers to it (agreement
bias); (c) the model never uses `uncertain` or a confidence below 1.

## What v2 changes (`vulnreview/llm_triage.py`, `SYSTEM_PROMPT_V2`, `VERDICT_SCHEMA_V2`)

1. States that static analysis tools raise many false alarms and asks to judge the **flagged line**.
2. Asks for three structured observations **before** the verdict: `flagged_line_role`
   (dangerous_operation / untrusted_input_source / data_flow_step / import_or_definition / configuration /
   other), `untrusted_input` (yes / no / unknown) and `safe_handling` (the sanitiser or safe API, or "none").
3. Gives the verdict rule in words: true_positive only if the flagged line is part of a real weakness
   (its dangerous operation or setting, or the source or a step of an unsafe flow); false_positive if the
   line is only an import or definition, if the data is neutralised, or if no harm is possible.
4. Asks for lower confidence when unsure, and for `patched_lines` that replace only the flagged line,
   at the same indentation, with real line breaks.

The user prompt (finding, rules, tool messages, +/-8 numbered lines with redaction) is unchanged, so
v1 and v2 differ only in the system prompt and the answer schema.

## Runs (`python scripts/run_llm_experiments.py --prompt v2`)

dev, holdout, holdout_renamed and SecurityEval, temperature 0, seed 42, same frozen inputs
(`experiments/llm_inputs/MANIFEST.sha256`), same model and machine. No sampled runs, no label opinion.

## Decision rules fixed now

* Main result = holdout, flow-level truth, policy KEEP-UNSURE. O3 is met if false-positive records fall by
  >= 50 % and case recall falls by <= 5 percentage points. Sink-level numbers and policy STRICT are
  reported next to it.
* The LLM is also compared with the non-LLM import-warning filter (`docs/root_cause_analysis.md`); if the
  LLM does not beat that filter, this is stated.
* SecurityEval has no safe files: only the recall loss is measured there. A loss > 5 pp on SecurityEval
  is reported as a failure of v2 even if the holdout meets O3.
* The holdout has only 4 false-positive records at flow level, so a reduction is a count out of 4
  (e.g. 2/4 = 50 %) and is reported with that count, not only as a percentage.
* v1 results stay in the report unchanged; v2 does not replace them.
