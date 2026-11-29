# SandboxAgent Evaluation Results

- **Provider**: `fake` (`fake-llm-v1`)
- **Sandbox Mode**: `inprocess_fallback`
- **Benchmark Size**: 32 tasks

| Configuration | Max Retries | pass@1 (%) | pass@final (%) | Avg Attempts (Success) | Avg Latency (ms) | Avg Tokens | Avg Cost (USD) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Single-Shot (no critic) | 0 | 71.9% | 71.9% | 1.00 | 4.3 | 540.0 | $0.00054 |
| Self-Correcting (critic loop) | 4 | 71.9% | 100.0% | 1.28 | 2.2 | 641.2 | $0.00064 |

## Failure-Category Breakdown

- **Single-Shot (no critic)**: `assertion_error`: 7, `runtime_error`: 2
- **Self-Correcting (critic loop)**: None (100% passed)
