# G-K2 (60 dB) tuning report — ADR-004/005

> Status update (2026-12-23, SPEC 1.1 / ADR-010, final review R2
> FINAL_VERDICT: FAIL): this is a chronological tuning record. The
> adjudication items named below were since decided — robust GCV
> alpha=1.4 ratified into SPEC 1.1, q=1.1 penalty not adopted, KS-C
> calibration approved, KS-F per amended section 11.1, knot placement
> recorded in SPEC 1.1 — and G-K2 is archived as FAIL (route A);
> PASS would need a future SPEC 2.0 decision. Historical numbers and
> wording below are retained as measured at the time.

## Noise definition check

`data/synthetic.py`: white Gaussian noise per point,
`sigma = RMS(C_true) * 10^(-SNR_dB/20)`, `C(0)` kept exactly 1, drawn from
`Generator(PCG64(seed))`. This is the standard power-SNR definition
(`SNR_dB = 10*log10(P_C / P_noise) = 20*log10(RMS(C_true)/sigma)`), so the
definition itself is sound. At 60 dB, `sigma = 1e-3 * RMS(C_true)`; on the
12 gate groups `RMS(C_true)` is 0.47..0.93 (C decays little inside the
window), so sigma is 4.7e-4..9.3e-4 absolute. Note the noise enters both
the right-hand side `b = 1 - C` and the operator through
`H = integral(C)`, i.e. correlated errors-in-variables, which is harder
than right-hand-side noise alone. The noise definition was not changed.

## Protocol (anti-overfitting)

Hyperparameters were selected only on an independent tuning seed set: the
12 gate 60 dB parameter groups regenerated with 6 fresh noise seeds each
(72 fixtures, seed base 910000). A second validation seed set (base
720000, 72 fixtures) checked the choice; the 12 gate fixtures were only
evaluated afterwards. Selection objective on tuning: RMS relative L2
kernel error. Reproduce with `scripts/gk2_tuning_probe.py`
(writes `reports/gk2_tuning.json`) and `scripts/gate_probe.py`.

Explored within PLAN 14.2 ADR scope: default basis count 12/24/32/48
(24 retained), knot exponent 1.0-3.0 (2.0 retained), minimum knot gap,
exp/blend/geometric/offset knot families and knot-grid phase, robust-GCV
alpha 0.5-10, lambda grid density (31/61/121/261), range and offset
(31 points, 1e-10..1e3 retained — no tuning gain from denser/narrower),
column-scale penalty exponent q 0-2. Adopted: minimum interior gap
`max(dt, 0.008*t_max)` (ADR-004), q = 1.1 and alpha = 1.75 (ADR-005).

## Results

Before (HEAD ec4ca57, failure evidence): G-K2 gate mean 5.41%, max 8.77%,
7/12 over 5%; tuning mean 6.02%, RMS 6.32%, max 10.11%, 53/72 over;
validation mean 6.26%, RMS 6.48%, max 11.41%, 61/72 over. G-K1 clean max
1.60% PASS; G-K3 PASS.

After ADR-004/005:

| set | mean | RMS | max | over 5% | oracle-lambda mean/max/over |
|---|---:|---:|---:|---:|---|
| tuning (72) | 3.22% | 3.68% | 8.02% | 13 | 2.63% / 7.24% / 5 |
| validation (72) | 3.55% | 4.15% | 12.47% | 17 | 3.09% / 12.48% / 12 |
| gate 60 dB (12) | 3.03% | 3.47% | 7.63% | 1 | 2.43% / 5.10% / 1 |

G-K1 clean: PASS, max 1.53% (30 fixtures). G-K3 40 dB: PASS, 12/12
(error <= 10% or sensitivity > 10%), max error 22.15%.
**G-K2: FAIL** — 1/12 gate fixtures over 5% (KS-B-02-n60, 7.63%).
Tuning and validation agree qualitatively (validation slightly worse:
mean +0.33 pt, more over-gate), so the improvement is not a tuning-seed
artifact, and neither set supports a per-fixture 5% claim.

Gate 60 dB per fixture (error / oracle-lambda error / sensitivity):
KS-A-01 2.62/2.16/14.8%, KS-A-02 4.98/3.74/22.9%, KS-A-03 2.49/2.13/12.0%,
KS-A-04 2.05/1.03/8.5%, KS-B-01 2.93/2.72/10.0%, KS-B-02 7.63/5.10/21.8%,
KS-B-03 1.13/1.04/6.5%, KS-B-04 1.13/0.78/11.3%, KS-C-01 3.46/3.45/25.6%,
KS-C-02 3.26/2.87/95.8%, KS-C-03 2.06/2.04/37.6%, KS-C-04 2.59/2.15/49.8%.

## Why it still fails

KS-B-02 (A1=2, tau1=0.05, A2=0.3, tau2=0.4) is systematically hardest:
tuning mean 6.70% (5/6 over), validation mean 7.04% (5/6 over), gate
7.63%; oracle-lambda means 4.70% / 6.03% / 5.10%. GCV selects
lambda=0.0171 on the gate fixture vs oracle ~0.0063 (one grid step,
factor 2.71); clean-data bias at lambda=0.017 is already ~5% for this
kernel. Crucially, even oracle lambda exceeds 5% on the gate fixture
(5.10%) and on 5/72 tuning and 12/72 validation fixtures, so within this
estimator class (cubic B-spline + D2 Tikhonov + GCV) the per-fixture 5%
gate at 60 dB is not reachable by ADR-scope details alone. Closing it
would need a spec-level change (e.g. different penalty/weighting or gate
definition), which was not made.

## Sensitivity-gate coverage

Over-gate fixtures rejected by sensitivity > 10%: gate 1/1, tuning
10/13, validation 13/17. But the sensitivity flag also fires on 75% /
51% / 49% of all 60 dB estimates in those sets, including most
under-gate ones, so it does not selectively cover the failures; as an
extrapolation gate it would reject about half of acceptable 60 dB
estimates. This is recorded for the T007 decay-gate work; the 10%
threshold was not changed.

## T013 spec-faithful re-evaluation (ADR-008)

Independent review found ADR-002/005 (robust GCV alpha=1.75, penalty
q=1.1) outside PLAN 14.2. Production defaults reverted to BOOK 5.5
verbatim: plain GCV (alpha=1), penalty ||D2 a|| (q=1); knot placement
(ADR-001/004) retained (later recorded in SPEC 1.1). Re-measured with the same
protocol (`scripts/gk2_tuning_probe.py`, `scripts/gate_probe.py`):

| set | mean | RMS | max | over 5% | sens>10% | oracle mean/max/over |
|---|---:|---:|---:|---:|---:|---:|
| gate 60 dB (12) | 3.71% | 4.04% | 6.25% | 3 | 12/12 | 3.21% / 6.10% / 3 |
| tuning 910000 (72) | 6.19% | 13.02% | 98.24% | 26 | 72/72 | 3.42% / 7.38% / 17 |
| validation 720000 (72) | 4.53% | 5.26% | 15.85% | 20 | 71/72 | 3.36% / 9.71% / 9 |

Gate per-fixture errors: KS-A-01 3.95%, A-02 6.25%, A-03 4.16%,
A-04 2.67%, B-01 2.70%, B-02 4.97%, B-03 1.96%, B-04 2.58%,
C-01 5.23%, C-02 2.52%, C-03 6.20%, C-04 1.36%. Allow rate 0/12 at
60 dB and 0/12 at 40 dB (sensitivity rejects everything noisy; median
gate sensitivity ~150%). Clean G-K1 PASS (max 0.98%, 30/30 allowed).
**G-K2: FAIL** (3/12 over). Plain-GCV under-smoothing is real
(tuning max 98.24%); PLAN 14.2-scope re-tuning (basis count, knot
gap, lambda grid bounds) reached no passing configuration -- see
ADR-008 for the explored ranges and why the grid was not truncated.
Robust GCV + q=1.1 was then a spec-owner adjudication item with its
measured benefit quantified in ADR-008; it was not the default
(SPEC 1.1 later ratified alpha=1.4 with q=1; q=1.1 not adopted).

## ADR-009 re-evaluation (robust GCV alpha=1.4, knot gap 0.010, q=1)

Second repair round, same protocol (select on tuning 910000, check
validation 720000, gate last). Explored alpha in [1.1, 3], knot gap
gf in [0.002, 0.032], lambda-grid range/offset; penalty ||D2 a||
(q=1), 31-point grid 1e-10..1e3, thresholds, truth and noise
unchanged. gf=0.010 improves the oracle-lambda bound itself (tuning
oracle mean 3.42% -> 3.00%, over 17 -> 10/72); alpha=1.4 is the
Kim & Gu 2004 / Wood 2006 gamma value on the tuning-RMS plateau
(alpha 1.2-1.6 within 4.03-4.08%); grid range/offset changes gave no
gain beyond noise and were not adopted. Full argument: ADR-009.

| set | mean | RMS | max | over 5% | sens>10% | allowed | oracle mean/max/over |
|---|---:|---:|---:|---:|---:|---:|---|
| tuning (72) | 3.47% | 4.05% | 10.77% | 16 | 81% | 13/72 | 3.00% / 7.44% / 10 |
| validation (72) | 3.52% | 4.01% | 11.55% | 15 | 71% | 20/72 | 3.00% / 11.24% / 8 |
| gate 60 dB (12) | 3.32% | 3.76% | 6.24% | 3 | 100% | 0/12 | 2.84% / 5.40% / 2 |

Gate per-fixture errors: KS-A-01 2.73%, A-02 5.28%, A-03 3.21%,
A-04 1.52%, B-01 2.11%, B-02 6.23%, B-03 2.13%, B-04 1.53%,
C-01 4.92%, C-02 2.54%, C-03 6.24%, C-04 1.33%. Clean G-K1 PASS
(max 1.00%, 30/30 allowed). 40 dB gate: mean 13.12%, max 38.39%,
allowed 0/12, G-K3 PASS (0 violations). **G-K2: FAIL** (3/12 over,
all sensitivity-rejected). This dominates the spec-faithful
configuration on every set (tuning max 98.24% -> 10.77%, over
26 -> 16/72; validation over 20 -> 15/72; gate mean 3.71% -> 3.32%)
and is adopted as default on that basis, without meeting G-K2.
Even oracle lambda fails the gate at gf=0.010 (2/12 over), so no
selection/knot/grid detail in scope closes G-K2; the q=1.1 penalty
(ADR-005, gate 1/12 over) was not adopted under SPEC 1.1. Earlier
FAIL evidence in this report is retained verbatim.
