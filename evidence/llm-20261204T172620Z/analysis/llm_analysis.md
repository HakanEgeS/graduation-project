# LLM experiment llm-20261204T172620Z

Model qwen2.5-coder:7b (digest dae161e27b0e90dd185), Ollama 0.40.21, GPU NVIDIA GeForce RTX 4060, 621.14, 8188 MiB

| run | records | valid | TP/FP/unsure | FP before -> after (flow) | FP reduction | recall before -> after | loss pp | O3 |
|---|---|---|---|---|---|---|---|---|
| dev_t0_s42 | 19 | 19 | 19/0/0 | 4 -> 4 | 0.0 | 1.0 -> 1.0 | 0.0 | False |
| holdout_t0_s42 | 28 | 28 | 28/0/0 | 4 -> 4 | 0.0 | 0.882 -> 0.882 | 0.0 | False |
| holdout_t0_s42_repeat | 28 | 28 | 28/0/0 | 4 -> 4 | 0.0 | 0.882 -> 0.882 | 0.0 | False |
| holdout_renamed_t0_s42 | 28 | 28 | 27/1/0 | 4 -> 3 | 0.25 | 0.882 -> 0.882 | 0.0 | False |
| securityeval_t0_s42 | 129 | 128 | 128/0/0 | 0 -> 0 | None | 0.661 -> 0.661 | 0.0 | None |
| holdout_t07_s1 | 28 | 26 | 26/0/0 | 4 -> 4 | 0.0 | 0.882 -> 0.882 | 0.0 | False |
| holdout_t07_s2 | 28 | 28 | 28/0/0 | 4 -> 4 | 0.0 | 0.882 -> 0.882 | 0.0 | False |
| holdout_t07_s3 | 28 | 27 | 27/0/0 | 4 -> 4 | 0.0 | 0.882 -> 0.882 | 0.0 | False |

## Stability
```
{
 "repeat_same_settings": {
  "common": 28,
  "only_a": 0,
  "only_b": 0,
  "same_verdict": [
   1.0,
   0.879,
   1.0
  ],
  "same_cwe": [
   1.0,
   0.879,
   1.0
  ],
  "identical_raw_response": [
   0.75,
   0.566,
   0.873
  ]
 },
 "renamed_identifiers": {
  "common": 28,
  "only_a": 0,
  "only_b": 0,
  "same_verdict": [
   0.964,
   0.823,
   0.994
  ],
  "same_cwe": [
   1.0,
   0.879,
   1.0
  ],
  "identical_raw_response": [
   0.0,
   0.0,
   0.121
  ]
 },
 "sampled_t07": {
  "runs": 3,
  "common": 28,
  "all_same_verdict": [
   0.893,
   0.728,
   0.963
  ],
  "all_same_cwe": [
   0.786,
   0.605,
   0.898
  ],
  "explanation_jaccard_mean": 0.387
 }
}
```

## Patches (holdout): 24 TP verdicts, compiles (0.833, 0.641, 0.933), pass (1)-(3) (0.583, 0.388, 0.755), O4 met False

## Label second opinion (model, not human): agreement 0.818, kappa 0.552, 25 disagreements to re-check
