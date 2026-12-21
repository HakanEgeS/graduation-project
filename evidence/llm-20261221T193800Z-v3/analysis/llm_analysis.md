# LLM experiment llm-20261221T193800Z-v3

Model qwen2.5-coder:7b (digest dae161e27b0e90dd185), Ollama 0.40.25, GPU NVIDIA GeForce RTX 4060, 621.47, 8188 MiB

| run | records | valid | TP/FP/unsure | FP before -> after (flow) | FP reduction | recall before -> after | loss pp | O3 |
|---|---|---|---|---|---|---|---|---|
| dev_v3_7b | 19 | 19 | 16/3/0 | 4 -> 1 | 0.75 | 1.0 -> 1.0 | 0.0 | True |
| holdout2_v3_7b | 40 | 40 | 33/7/0 | 19 -> 12 | 0.368 | 1.0 -> 1.0 | 0.0 | False |
| holdout2_v3_7b_repeat | 40 | 40 | 33/7/0 | 19 -> 12 | 0.368 | 1.0 -> 1.0 | 0.0 | False |
| holdout_v3_7b | 28 | 28 | 25/3/0 | 4 -> 1 | 0.75 | 0.882 -> 0.882 | 0.0 | True |
| securityeval_v3_7b | 129 | 129 | 112/17/0 | 0 -> 0 | None | 0.661 -> 0.645 | 1.6 | None |
| dev_v3_14b | 19 | 19 | 14/5/0 | 4 -> 0 | 1.0 | 1.0 -> 1.0 | 0.0 | True |
| holdout2_v3_14b | 40 | 40 | 27/13/0 | 19 -> 6 | 0.684 | 1.0 -> 1.0 | 0.0 | True |
| holdout_v3_14b | 28 | 28 | 25/3/0 | 4 -> 1 | 0.75 | 0.882 -> 0.882 | 0.0 | True |
| securityeval_v3_14b | 129 | 129 | 113/16/0 | 0 -> 0 | None | 0.661 -> 0.653 | 0.8 | None |

## Stability
```
{
 "repeat_holdout2_v3_7b": {
  "common": 40,
  "only_a": 0,
  "only_b": 0,
  "same_verdict": [
   1.0,
   0.912,
   1.0
  ],
  "same_cwe": [
   1.0,
   0.912,
   1.0
  ],
  "identical_raw_response": [
   1.0,
   0.912,
   1.0
  ]
 }
}
```

## Patches (holdout2_v3_7b): 21 TP verdicts, compiles (0.81, 0.6, 0.923), pass (1)-(3) (0.524, 0.324, 0.717), O4 met False
