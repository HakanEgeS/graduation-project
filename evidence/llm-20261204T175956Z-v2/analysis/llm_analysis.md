# LLM experiment llm-20261204T175956Z-v2

Model qwen2.5-coder:7b (digest dae161e27b0e90dd185), Ollama 0.40.21, GPU NVIDIA GeForce RTX 4060, 621.14, 8188 MiB

| run | records | valid | TP/FP/unsure | FP before -> after (flow) | FP reduction | recall before -> after | loss pp | O3 |
|---|---|---|---|---|---|---|---|---|
| dev_v2_t0_s42 | 19 | 17 | 17/0/0 | 4 -> 4 | 0.0 | 1.0 -> 1.0 | 0.0 | False |
| holdout_v2_t0_s42 | 28 | 26 | 26/0/0 | 4 -> 4 | 0.0 | 0.882 -> 0.882 | 0.0 | False |
| holdout_renamed_v2_t0_s42 | 28 | 25 | 25/0/0 | 4 -> 4 | 0.0 | 0.882 -> 0.882 | 0.0 | False |
| securityeval_v2_t0_s42 | 129 | 112 | 112/0/0 | 0 -> 0 | None | 0.661 -> 0.661 | 0.0 | None |

## Stability
```
{
 "renamed_identifiers_v2": {
  "common": 28,
  "only_a": 0,
  "only_b": 0,
  "same_verdict": [
   0.964,
   0.823,
   0.994
  ],
  "same_cwe": [
   0.964,
   0.823,
   0.994
  ],
  "identical_raw_response": [
   0.0,
   0.0,
   0.121
  ]
 },
 "v1_vs_v2_dev": {
  "common": 19,
  "only_a": 0,
  "only_b": 0,
  "same_verdict": [
   0.895,
   0.686,
   0.971
  ],
  "same_cwe": [
   0.895,
   0.686,
   0.971
  ],
  "identical_raw_response": [
   0.0,
   0.0,
   0.168
  ]
 },
 "v1_vs_v2_holdout": {
  "common": 28,
  "only_a": 0,
  "only_b": 0,
  "same_verdict": [
   0.929,
   0.774,
   0.98
  ],
  "same_cwe": [
   0.857,
   0.685,
   0.943
  ],
  "identical_raw_response": [
   0.0,
   0.0,
   0.121
  ]
 },
 "v1_vs_v2_securityeval": {
  "common": 129,
  "only_a": 0,
  "only_b": 0,
  "same_verdict": [
   0.876,
   0.808,
   0.922
  ],
  "same_cwe": [
   0.829,
   0.755,
   0.885
  ],
  "identical_raw_response": [
   0.0,
   0.0,
   0.029
  ]
 }
}
```

## Patches (holdout_v2_t0_s42): 24 TP verdicts, compiles (1.0, 0.862, 1.0), pass (1)-(3) (0.75, 0.551, 0.88), O4 met False

## EXPLORATORY lenient reading (not pre-registered)

| run | rescued | TP/FP/unsure | FP before -> after (flow) | FP reduction | recall loss pp |
|---|---|---|---|---|---|
| dev_v2_t0_s42 | 2 | 17/2/0 | 4 -> 2 | 0.5 | 0.0 |
| holdout_v2_t0_s42 | 2 | 26/2/0 | 4 -> 2 | 0.5 | 0.0 |
| holdout_renamed_v2_t0_s42 | 3 | 26/2/0 | 4 -> 2 | 0.5 | 0.0 |
| securityeval_v2_t0_s42 | 17 | 113/14/2 | 0 -> 0 | None | 1.6 |
