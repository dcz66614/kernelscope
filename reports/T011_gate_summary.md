# T011 full gate summary (G-K1..G-K10)

Regenerate with `python scripts/repro_p064.py` (full data:
`reports/T011_gate_summary.json`; performance detail:
`reports/T011_performance.json`; offline detail:
`reports/T012_privacy_offline.txt`). Exit code is non-zero while
any gate FAILs. G-K2 FAIL below is the measured outcome under
SPEC 1.1 / ADR-010 (robust GCV alpha=1.4 ratified into the spec,
BOOK 5.5 ||D2 a|| penalty q=1 unchanged, q=1.1 not adopted;
KS-C calibration approved, KS-F per amended section 11.1),
reported with numbers, not masked. Archived as FAIL (final
review R2 FINAL_VERDICT: FAIL); PASS would need SPEC 2.0.

| gate | status | measured |
|---|---|---|
| G-K1 | PASS | max err 1.00%, max cond 7.92e+04, allowed 30/30 |
| G-K2 | FAIL | max err 6.24%, mean 3.32%, over gate: KS-A-02-n60 5.28% (REJECT_REGULARIZATION_UNSTABLE), KS-B-02-n60 6.23% (REJECT_REGULARIZATION_UNSTABLE), KS-C-03-n60 6.24% (REJECT_REGULARIZATION_UNSTABLE); allowed 0/12 |
| G-K3 | PASS | max err 38.39%, allowed 0/12, violations [] |
| G-K4 | PASS | max RMSE full 0.551%, extrapolation 0.616% (30 gate-passing) |
| G-K5 | PASS | max spectrum err rectangular 0.968%, Hann 0.425%, mask points min 8, median 26 |
| G-K6 | PASS | false allows 0/54 rejection fixtures |
| G-K7 | PASS | max abs diff 2.22e-16 |
| G-K8 | PASS | max abs diff 0 |
| G-K9 | PASS | P95 1189.3 ms, median 1030.3 ms, peak RSS 154.4 MiB (25 runs, 512 points, 5x) |
| G-K10 | PASS | unshare -rn network namespace, loopback only, no external route |

## Allow rates

| set | allowed |
|---|---:|
| clean_KS_A | 10/10 |
| clean_KS_B | 10/10 |
| clean_KS_C | 10/10 |
| clean_KS_ABC | 30/30 |
| noise60_KS_ABC | 0/12 |
| noise40_KS_ABC | 0/12 |
| rejection_DEF_all | 0/54 |

Overall: **FAIL**
