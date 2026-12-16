# LID Benchmark

- Generated: 2026-12-15T15:54:12.282277+00:00
- Eval set: `paper-dib/comparison/results/their_lid_testset.jsonl` (200 rows)
- Target language: `so`

## Overall

| Backend | Recall | Precision | docs/sec |
|---|---:|---:|---:|
| lingua | 0.950 | 0.884 | 191 |
| whatlang | 0.000 | 0.000 | 8909 |

## By length bucket (recall / precision)


### lingua

| Bucket (words) | n | positives | Recall | Precision |
|---|---:|---:|---:|---:|
| 1-7 | 172 | 37 | 0.946 | 0.875 |
| 8-15 | 28 | 3 | 1.000 | 1.000 |

### whatlang

| Bucket (words) | n | positives | Recall | Precision |
|---|---:|---:|---:|---:|
| 1-7 | 172 | 37 | 0.000 | 0.000 |
| 8-15 | 28 | 3 | 0.000 | 0.000 |

## Recommendation

**lingua** (highest recall, then precision).
