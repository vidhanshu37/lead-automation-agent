# Evaluation report

Dataset: 34 synthetic labelled leads in `eval/leads.csv`, plus 3 duplicate checks.
Prompt version: v3. Each model was run once.

| Metric | openai/gpt-oss-20b | openai/gpt-oss-120b |
|---|---|---|
| Routing accuracy | 85% | 91% |
| Budget accuracy | 97% | 97% |
| Timeline accuracy | 100% | 100% |
| Score accuracy (Hot/Warm/Cold) | 73% | 93% |
| Hot recall | 67% | 100% |
| Errors | 0 | 0 |
| Median latency (s) | 6.6 | 7.04 |
| Avg tokens per lead | 843 | 839 |
| Cost per lead (USD) | set PRICE_IN_PER_M and PRICE_OUT_PER_M | set PRICE_IN_PER_M and PRICE_OUT_PER_M |

## openai/gpt-oss-20b

Confusion matrix over 15 Hot/Warm/Cold cases (rows = expected):

| Expected | Hot | Warm | Cold | None |
|---|---|---|---|---|
| Hot | 4 | 0 | 0 | 2 |
| Warm | 0 | 4 | 0 | 2 |
| Cold | 0 | 0 | 3 | 0 |

| Class | Precision | Recall |
|---|---|---|
| Hot | 100% | 67% |
| Warm | 100% | 67% |
| Cold | 100% | 100% |

Duplicate handling:
- PASS: same person from website and Instagram is one lead
- PASS: repeated webhook creates no new record or message
- PASS: same phone in different formats is one lead

Routing failures:
- #10 (warm): expected follow_up, got handover
- #11 (warm_hinglish): expected follow_up, got handover
- #19 (missing): expected clarify, got handover
- #20 (missing_hinglish): expected clarify, got handover
- #31 (spam): expected close, got handover

## openai/gpt-oss-120b

Confusion matrix over 15 Hot/Warm/Cold cases (rows = expected):

| Expected | Hot | Warm | Cold | None |
|---|---|---|---|---|
| Hot | 6 | 0 | 0 | 0 |
| Warm | 0 | 5 | 0 | 1 |
| Cold | 0 | 0 | 3 | 0 |

| Class | Precision | Recall |
|---|---|---|
| Hot | 100% | 100% |
| Warm | 100% | 83% |
| Cold | 100% | 100% |

Duplicate handling:
- PASS: same person from website and Instagram is one lead
- PASS: repeated webhook creates no new record or message
- PASS: same phone in different formats is one lead

Routing failures:
- #7 (warm): expected follow_up, got handover
- #19 (missing): expected clarify, got handover
- #29 (opt_out_hinglish): expected opt_out, got clarify
