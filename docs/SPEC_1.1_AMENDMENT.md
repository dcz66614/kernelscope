# P064 KernelScope SPEC 1.1 Amendment (2026-12-23, final-review R1 fix round)

SPEC 1.0.0 remains the frozen baseline (PROJECT_BOOK / IMPLEMENTATION_PLAN
hashes in SPEC_FREEZE). This amendment is the formal spec revision that
final review R1 (Gemini Neon High, FINAL_VERDICT: FAIL,
https://gemini.google.com/app/66249b3f1e847d5a) required. **No gate is
weakened.** G-K2 (60 dB kernel relative L2 error ≤ 5% per fixture)
remains FAIL and is archived as FAIL; this amendment does not re-define
it as "≤5% or rejected".

## §5.5 regularization (amended)

- Robust GCV with alpha = 1.4 is ratified into the spec text:
  GCV_alpha = (RSS/N) / (1 - alpha*tr(H)/N)^2, alpha = 1.4
  (Kim & Gu 2004; Wood 2006, mgcv gamma = 1.4). R1 correctly held this
  is a selection-criterion change, not a PLAN §14.2 grid detail.
- Knot placement is recorded: clamped cubic B-spline, quadratic-spaced
  interior knots, minimum interior gap max(dt, 0.010*t_max)
  (ADR-001/004/009). The implicit coupling between non-uniform knots
  and the equal-weight coefficient second-difference penalty is
  disclosed here and in ADR-010.
- Solver: each lambda is solved by QR of the stacked system
  [Xs; lambda*P]; explicit normal-equation inversion is prohibited
  (it squares the condition number). tr(H) = ||Q_top||_F^2.
- Continuous penalty int (K''(t))^2 dt (and t-weighted variants) was
  implemented (`continuous_second_derivative_penalty`) and evaluated
  on the independent tuning (seed base 910000) and validation
  (720000) sets, never on the gate set for selection. It is
  **rejected for production**: oracle-lambda mean/max error
  6.33%/22.04% (tuning) vs D2 3.00%/7.44%; t^2-weighted variant
  oracle 2.58%/8.23% but GCV-selected 3.29%/13.17%, 14/72 over,
  no better than D2 3.47%/10.77%, 16/72 over. Production retains
  the D2 coefficient penalty. Full table: ADR-010.

## §11.1 KS-F expected mechanism (amended)

Clean KS-F rejects via the decay checks (REJECT_KERNEL_NOT_DECAYED,
10/10): the net kernel of a near-cancelling pair is identifiable from
exact data and the column-normalized condition number is bounded by
grid/basis (measured cond ≤ 8.2e4), so cond > 1e8 / sensitivity
cannot fire on clean KS-F in this estimator class. Noisy KS-F
(60/40 dB, groups 1-4) rejects via REJECT_REGULARIZATION_UNSTABLE
8/8 (sensitivity 0.24-6.32). The cond > 1e8 branch is covered by a
constructed unit test (cond ~4e16). KS-C calibration (ADR-007) stands
as approved by R1.

## §2.3 prior art (amended)

Added, per R1 live check (2026-12-23): `lucastepper/memtools`
(Tepper, Dalton & Netz, JCTC 20(8), 3061-3068, 2024; Volterra /
multi-exponential / GPO memory-kernel extraction; VolterraBasis builds
on it) and `hkiefer/mempred` (1-D time-series memory-kernel
extraction/prediction, arXiv:2409.15026). Neither provides the
fail-closed decay/sensitivity extrapolation gate + offline audit
workflow; both are closer numerical comparators than the 1.0.0 list
admitted. Star counts/licenses not re-verified here: 未核实.

## FR12 / archive (amended delivery requirements)

Playwright five-tab screenshots are required delivery evidence
(dev/CI only, not a runtime dependency): `screenshots/` with README
(commands, versions, hashes, non-blank checks). Review archive must
contain review/REVIEW_INDEX.md, review/REVIEW_PACK_R1.md,
review/coverage_matrix.csv and a full-coverage release/SHA256SUMS.txt
(source, lock, spec amendment, tests, reports, screenshots, zip,
wheel).

## G-K2 status under SPEC 1.1

FAIL, unchanged: gate 3/12 over (max 6.24%), tuning 16/72,
validation 15/72; per-fixture oracle-lambda still 2/12 gate,
10/72 tuning, 8/72 validation over. Within this estimator class the
per-fixture 5% gate at 60 dB is statistically unreachable; closing it
needs a different estimator class or a future spec decision by the
spec owner, not a threshold edit in this round.
