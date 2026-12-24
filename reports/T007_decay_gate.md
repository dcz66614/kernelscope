# T007 decay-gate report

Frozen BOOK 5.5-5.7 thresholds, applied unchanged. Regenerate with
`python scripts/repro_p064.py --decay-gate` (full data:
`reports/T007_decay_gate.json`).

## Allow rates (measured)

| set | allowed |
|---|---:|
| clean_KS_AB | 20/20 |
| clean_KS_C | 10/10 |
| clean_KS_ABC_qualified | 30/30 |
| noise60_KS_ABC | 0/12 |
| noise40_KS_ABC | 0/12 |
| rejection_set_DEF_all | 0/54 |
| clean_KS_F | 0/10 |
| noise_KS_F | 0/8 |

## Notes

- Frozen BOOK 5.5-5.7 thresholds applied unchanged.
- Fixture parameters calibrated per ADR-007 (BOOK 11 freezes parameter families, not values); pre-calibration evidence (KS-C clean 0/10, KS-F clean 10/10 allowed) is retained in reports/archive_pre_calibration/.
- KS-C clean: gamma*t_max in [5.1, 5.5], true tail envelope ~1% of max, decay start ~0.56-0.65 of window.
- KS-F clean: near-cancellation timescales comparable to the window; rejected by the frozen decay checks (tail RMS / decay deadline). Clean condition/sensitivity do not fire for this family (ADR-007 probe evidence); with noise the sensitivity check fires.
- 60 dB allow rate is sensitivity-limited; the sensitivity flag is not selective (see reports/gk2_tuning.md).

## Per-fixture decisions

| fixture | status | kernel err | tail ratio | decay t | slope | sens | cond |
|---|---|---:|---:|---:|---:|---:|---:|
| KS-A-01 | EXTRAPOLATION_ALLOWED | 0.15% | 0.02% | 0.7 | -4.87 | 0.00% | 7.51e+04 |
| KS-A-02 | EXTRAPOLATION_ALLOWED | 0.42% | 0.00% | 0.4 | -4.73 | 0.00% | 7.4e+04 |
| KS-A-03 | EXTRAPOLATION_ALLOWED | 0.11% | 0.13% | 1.7 | -1.95 | 0.00% | 6.44e+04 |
| KS-A-04 | EXTRAPOLATION_ALLOWED | 0.09% | 0.02% | 1.4 | -2.43 | 0.00% | 5.7e+04 |
| KS-A-05 | EXTRAPOLATION_ALLOWED | 0.32% | 0.00% | 0.575 | -5.67 | 0.00% | 5.97e+04 |
| KS-A-06 | EXTRAPOLATION_ALLOWED | 0.15% | 0.02% | 1.05 | -3.25 | 0.01% | 6.86e+04 |
| KS-A-07 | EXTRAPOLATION_ALLOWED | 0.20% | 0.00% | 0.9 | -3.89 | 0.00% | 6.07e+04 |
| KS-A-08 | EXTRAPOLATION_ALLOWED | 0.15% | 0.02% | 1.4 | -2.43 | 0.00% | 2.11e+04 |
| KS-A-09 | EXTRAPOLATION_ALLOWED | 0.48% | 0.00% | 0.441 | -8.11 | 0.00% | 7.02e+04 |
| KS-A-10 | EXTRAPOLATION_ALLOWED | 0.11% | 0.10% | 2.05 | -1.62 | 0.00% | 1.85e+04 |
| KS-B-01 | EXTRAPOLATION_ALLOWED | 0.40% | 0.76% | 1.54 | -1.62 | 0.01% | 6.21e+04 |
| KS-B-02 | EXTRAPOLATION_ALLOWED | 0.89% | 0.38% | 0.755 | -2.43 | 0.01% | 7.44e+04 |
| KS-B-03 | EXTRAPOLATION_ALLOWED | 0.34% | 0.75% | 2.05 | -1.22 | 0.00% | 3.75e+04 |
| KS-B-04 | EXTRAPOLATION_ALLOWED | 0.40% | 0.28% | 1.22 | -1.94 | 0.01% | 4.98e+04 |
| KS-B-05 | EXTRAPOLATION_ALLOWED | 0.32% | 0.72% | 2.51 | -0.974 | 0.00% | 4.28e+04 |
| KS-B-06 | EXTRAPOLATION_ALLOWED | 0.44% | 0.11% | 0.945 | -2.16 | 0.01% | 5.21e+04 |
| KS-B-07 | EXTRAPOLATION_ALLOWED | 0.39% | 0.17% | 1.04 | -2.78 | 0.00% | 6.33e+04 |
| KS-B-08 | EXTRAPOLATION_ALLOWED | 0.33% | 0.10% | 0.635 | -3.25 | 0.01% | 5.66e+04 |
| KS-B-09 | EXTRAPOLATION_ALLOWED | 0.22% | 0.65% | 2.18 | -1.08 | 0.00% | 5.23e+04 |
| KS-B-10 | EXTRAPOLATION_ALLOWED | 0.29% | 0.38% | 1.75 | -1.39 | 0.00% | 3.38e+04 |
| KS-C-01 | EXTRAPOLATION_ALLOWED | 0.14% | 0.89% | 2.16 | -1.44 | 0.19% | 7.57e+04 |
| KS-C-02 | EXTRAPOLATION_ALLOWED | 0.16% | 1.03% | 3.36 | -0.982 | 0.21% | 7.19e+04 |
| KS-C-03 | EXTRAPOLATION_ALLOWED | 1.00% | 1.39% | 1.73 | -1.68 | 0.54% | 7.78e+04 |
| KS-C-04 | EXTRAPOLATION_ALLOWED | 0.26% | 1.27% | 2.73 | -1.16 | 0.25% | 7.25e+04 |
| KS-C-05 | EXTRAPOLATION_ALLOWED | 0.34% | 1.01% | 1.75 | -1.71 | 0.27% | 7.16e+04 |
| KS-C-06 | EXTRAPOLATION_ALLOWED | 0.17% | 1.15% | 1.93 | -1.58 | 0.22% | 7.92e+04 |
| KS-C-07 | EXTRAPOLATION_ALLOWED | 0.26% | 1.16% | 1.51 | -2.13 | 0.20% | 7.77e+04 |
| KS-C-08 | EXTRAPOLATION_ALLOWED | 0.08% | 1.04% | 3.51 | -0.929 | 0.07% | 6.81e+04 |
| KS-C-09 | EXTRAPOLATION_ALLOWED | 0.33% | 1.01% | 1.17 | -2.56 | 0.24% | 7.69e+04 |
| KS-C-10 | EXTRAPOLATION_ALLOWED | 0.12% | 1.15% | 1.97 | -1.53 | 0.17% | 7.26e+04 |
| KS-D-01 | REJECT_KERNEL_NOT_DECAYED | 0.00% | 100.00% | n/a | 6.09e-11 | 0.00% | 7.69e+04 |
| KS-D-02 | REJECT_KERNEL_NOT_DECAYED | 0.00% | 100.00% | n/a | 2.13e-13 | 0.00% | 6.68e+04 |
| KS-D-03 | REJECT_KERNEL_NOT_DECAYED | 0.00% | 100.00% | n/a | 1.1e-13 | 0.00% | 6.85e+04 |
| KS-D-04 | REJECT_KERNEL_NOT_DECAYED | 0.00% | 100.00% | n/a | -7.02e-14 | 0.00% | 5.54e+04 |
| KS-D-05 | REJECT_KERNEL_NOT_DECAYED | 0.00% | 100.00% | n/a | -7.68e-14 | 0.00% | 3.63e+04 |
| KS-D-06 | REJECT_KERNEL_NOT_DECAYED | 0.00% | 100.00% | n/a | 2.22e-11 | 0.00% | 7.77e+04 |
| KS-D-07 | REJECT_KERNEL_NOT_DECAYED | 0.00% | 100.00% | n/a | -5.84e-14 | 0.00% | 5.15e+04 |
| KS-D-08 | REJECT_KERNEL_NOT_DECAYED | 0.00% | 100.00% | n/a | -1.46e-13 | 0.00% | 4.47e+04 |
| KS-D-09 | REJECT_KERNEL_NOT_DECAYED | 0.00% | 100.00% | n/a | -5.66e-13 | 0.00% | 4.13e+04 |
| KS-D-10 | REJECT_KERNEL_NOT_DECAYED | 0.00% | 100.00% | n/a | -8e-14 | 0.00% | 5.78e+04 |
| KS-E-01 | REJECT_KERNEL_NOT_DECAYED | 0.00% | 84.33% | n/a | -0.0974 | 0.00% | 5.64e+04 |
| KS-E-02 | REJECT_KERNEL_NOT_DECAYED | 0.00% | 80.82% | n/a | -0.122 | 0.00% | 6.93e+04 |
| KS-E-03 | REJECT_KERNEL_NOT_DECAYED | 0.00% | 84.33% | n/a | -0.0649 | 0.00% | 1.8e+04 |
| KS-E-04 | REJECT_KERNEL_NOT_DECAYED | 0.00% | 84.33% | n/a | -0.0487 | 0.00% | 1.97e+04 |
| KS-E-05 | REJECT_KERNEL_NOT_DECAYED | 0.00% | 80.82% | n/a | -0.162 | 0.00% | 7.9e+04 |
| KS-E-06 | REJECT_KERNEL_NOT_DECAYED | 0.00% | 83.74% | n/a | -0.0811 | 0.00% | 3.3e+04 |
| KS-E-07 | REJECT_KERNEL_NOT_DECAYED | 0.00% | 84.33% | n/a | -0.0389 | 0.00% | 1.7e+04 |
| KS-E-08 | REJECT_KERNEL_NOT_DECAYED | 0.00% | 86.76% | n/a | -0.0541 | 0.00% | 1.61e+04 |
| KS-E-09 | REJECT_KERNEL_NOT_DECAYED | 0.00% | 75.29% | n/a | -0.108 | 0.00% | 5.94e+04 |
| KS-E-10 | REJECT_KERNEL_NOT_DECAYED | 0.00% | 89.26% | n/a | -0.0325 | 0.00% | 1.74e+04 |
| KS-F-01 | REJECT_KERNEL_NOT_DECAYED | 0.01% | 16.11% | n/a | -1.31 | 0.00% | 8.19e+04 |
| KS-F-02 | REJECT_KERNEL_NOT_DECAYED | 0.01% | 14.46% | n/a | -1.2 | 0.00% | 7.86e+04 |
| KS-F-03 | REJECT_KERNEL_NOT_DECAYED | 0.01% | 13.13% | n/a | -1.01 | 0.00% | 7.9e+04 |
| KS-F-04 | REJECT_KERNEL_NOT_DECAYED | 0.01% | 16.11% | n/a | -1.31 | 0.00% | 7.95e+04 |
| KS-F-05 | REJECT_KERNEL_NOT_DECAYED | 0.01% | 14.33% | n/a | -0.943 | 0.00% | 7.39e+04 |
| KS-F-06 | REJECT_KERNEL_NOT_DECAYED | 0.01% | 25.16% | n/a | -0.791 | 0.00% | 4.61e+04 |
| KS-F-07 | REJECT_KERNEL_NOT_DECAYED | 0.01% | 22.29% | n/a | -0.861 | 0.00% | 2.72e+04 |
| KS-F-08 | REJECT_KERNEL_NOT_DECAYED | 0.01% | 25.16% | n/a | -0.396 | 0.00% | 8.69e+03 |
| KS-F-09 | REJECT_KERNEL_NOT_DECAYED | 0.02% | 7.94% | 1.89 | -2.32 | 0.00% | 7.74e+04 |
| KS-F-10 | REJECT_KERNEL_NOT_DECAYED | 0.02% | 11.58% | n/a | -0.861 | 0.00% | 7.96e+04 |
| KS-A-01-n60 | REJECT_REGULARIZATION_UNSTABLE | 2.73% | 1.31% | 0.705 | 1.44 | 17.54% | 7.51e+04 |
| KS-A-01-n40 | REJECT_REGULARIZATION_UNSTABLE | 6.31% | 0.76% | 0.7 | 0.284 | 196.36% | 7.36e+04 |
| KS-A-02-n60 | REJECT_REGULARIZATION_UNSTABLE | 5.28% | 3.00% | 0.375 | 2.74 | 84.84% | 7.4e+04 |
| KS-A-02-n40 | REJECT_REGULARIZATION_UNSTABLE | 9.35% | 3.89% | n/a | 0.326 | 139.40% | 7.31e+04 |
| KS-A-03-n60 | REJECT_REGULARIZATION_UNSTABLE | 3.21% | 1.34% | 1.69 | -0.424 | 41.13% | 6.43e+04 |
| KS-A-03-n40 | REJECT_REGULARIZATION_UNSTABLE | 6.62% | 0.17% | 1.72 | -1.46 | 139.13% | 6.4e+04 |
| KS-A-04-n60 | REJECT_REGULARIZATION_UNSTABLE | 1.52% | 0.16% | 1.4 | -0.892 | 81.76% | 5.7e+04 |
| KS-A-04-n40 | REJECT_REGULARIZATION_UNSTABLE | 7.28% | 0.90% | 1.39 | 0.145 | 32.34% | 5.68e+04 |
| KS-B-01-n60 | REJECT_REGULARIZATION_UNSTABLE | 2.11% | 0.85% | 1.54 | -1.44 | 41.60% | 6.22e+04 |
| KS-B-01-n40 | REJECT_REGULARIZATION_UNSTABLE | 12.73% | 6.04% | n/a | 0.11 | 68.99% | 6.2e+04 |
| KS-B-02-n60 | REJECT_REGULARIZATION_UNSTABLE | 6.23% | 0.80% | 0.78 | -1.09 | 62.56% | 7.45e+04 |
| KS-B-02-n40 | REJECT_REGULARIZATION_UNSTABLE | 15.27% | 6.52% | n/a | 2.69 | 98.91% | 7.29e+04 |
| KS-B-03-n60 | REJECT_REGULARIZATION_UNSTABLE | 2.13% | 0.93% | 2.09 | -1.06 | 13.07% | 3.75e+04 |
| KS-B-03-n40 | REJECT_REGULARIZATION_UNSTABLE | 2.90% | 0.80% | 2.04 | -1.24 | 10.56% | 3.75e+04 |
| KS-B-04-n60 | REJECT_REGULARIZATION_UNSTABLE | 1.53% | 0.35% | 1.23 | -1.77 | 15.79% | 4.98e+04 |
| KS-B-04-n40 | REJECT_REGULARIZATION_UNSTABLE | 6.55% | 0.70% | 1.3 | -0.809 | 151.26% | 4.99e+04 |
| KS-C-01-n60 | REJECT_REGULARIZATION_UNSTABLE | 4.92% | 2.74% | 2.16 | -0.765 | 281.03% | 7.56e+04 |
| KS-C-01-n40 | REJECT_REGULARIZATION_UNSTABLE | 16.23% | 2.52% | 1.81 | -0.593 | 176.41% | 7.54e+04 |
| KS-C-02-n60 | REJECT_REGULARIZATION_UNSTABLE | 2.54% | 0.57% | 3.32 | -1.38 | 90.96% | 7.18e+04 |
| KS-C-02-n40 | REJECT_REGULARIZATION_UNSTABLE | 23.63% | 11.51% | n/a | -0.0909 | 214.88% | 7.08e+04 |
| KS-C-03-n60 | REJECT_REGULARIZATION_UNSTABLE | 6.24% | 5.60% | n/a | -0.507 | 103.96% | 7.78e+04 |
| KS-C-03-n40 | REJECT_REGULARIZATION_UNSTABLE | 38.39% | 0.67% | 1.46 | -1.43 | 169.25% | 7.7e+04 |
| KS-C-04-n60 | REJECT_REGULARIZATION_UNSTABLE | 1.33% | 1.12% | 2.75 | -1.42 | 46.33% | 7.25e+04 |
| KS-C-04-n40 | REJECT_REGULARIZATION_UNSTABLE | 12.16% | 6.15% | n/a | -0.185 | 421.34% | 7.27e+04 |
| KS-D-01-n60 | REJECT_KERNEL_NOT_DECAYED | 0.43% | 99.90% | n/a | 0.00569 | 9.45% | 7.68e+04 |
| KS-D-01-n40 | REJECT_REGULARIZATION_UNSTABLE | 0.92% | 97.84% | n/a | -0.00569 | 397.37% | 7.62e+04 |
| KS-D-02-n60 | REJECT_KERNEL_NOT_DECAYED | 0.02% | 99.96% | n/a | -0.000104 | 2.80% | 6.67e+04 |
| KS-D-02-n40 | REJECT_REGULARIZATION_UNSTABLE | 0.30% | 99.98% | n/a | 0.00126 | 31.05% | 6.64e+04 |
| KS-D-03-n60 | REJECT_KERNEL_NOT_DECAYED | 0.01% | 99.98% | n/a | -6.38e-05 | 7.95% | 6.85e+04 |
| KS-D-03-n40 | REJECT_REGULARIZATION_UNSTABLE | 0.09% | 99.99% | n/a | 0.00108 | 49.32% | 6.79e+04 |
| KS-D-04-n60 | REJECT_KERNEL_NOT_DECAYED | 0.02% | 100.00% | n/a | 0.000211 | 3.81% | 5.54e+04 |
| KS-D-04-n40 | REJECT_REGULARIZATION_UNSTABLE | 0.06% | 99.99% | n/a | 0.000563 | 36.04% | 5.53e+04 |
| KS-E-01-n60 | REJECT_KERNEL_NOT_DECAYED | 0.24% | 84.16% | n/a | -0.102 | 9.67% | 5.65e+04 |
| KS-E-01-n40 | REJECT_REGULARIZATION_UNSTABLE | 1.06% | 85.51% | n/a | -0.0735 | 20.68% | 5.67e+04 |
| KS-E-02-n60 | REJECT_KERNEL_NOT_DECAYED | 0.32% | 80.57% | n/a | -0.124 | 2.25% | 6.92e+04 |
| KS-E-02-n40 | REJECT_REGULARIZATION_UNSTABLE | 16.90% | 52.23% | n/a | -0.804 | 247.59% | 6.9e+04 |
| KS-E-03-n60 | REJECT_KERNEL_NOT_DECAYED | 0.23% | 84.20% | n/a | -0.0667 | 3.84% | 1.79e+04 |
| KS-E-03-n40 | REJECT_KERNEL_NOT_DECAYED | 0.33% | 83.80% | n/a | -0.0696 | 5.50% | 1.78e+04 |
| KS-E-04-n60 | REJECT_KERNEL_NOT_DECAYED | 0.15% | 84.34% | n/a | -0.0483 | 4.08% | 1.97e+04 |
| KS-E-04-n40 | REJECT_KERNEL_NOT_DECAYED | 0.32% | 83.86% | n/a | -0.0512 | 5.85% | 1.97e+04 |
| KS-F-01-n60 | REJECT_REGULARIZATION_UNSTABLE | 2.98% | 14.23% | n/a | -1.61 | 184.60% | 8.19e+04 |
| KS-F-01-n40 | REJECT_REGULARIZATION_UNSTABLE | 6.85% | 11.00% | n/a | -2.23 | 558.90% | 8.04e+04 |
| KS-F-02-n60 | REJECT_REGULARIZATION_UNSTABLE | 2.24% | 13.47% | n/a | -1.35 | 23.81% | 7.88e+04 |
| KS-F-02-n40 | REJECT_REGULARIZATION_UNSTABLE | 4.48% | 13.17% | n/a | -1.52 | 261.77% | 7.83e+04 |
| KS-F-03-n60 | REJECT_REGULARIZATION_UNSTABLE | 2.91% | 11.36% | n/a | -1.23 | 78.03% | 7.9e+04 |
| KS-F-03-n40 | REJECT_REGULARIZATION_UNSTABLE | 5.68% | 12.46% | n/a | -1.12 | 273.95% | 7.77e+04 |
| KS-F-04-n60 | REJECT_REGULARIZATION_UNSTABLE | 4.89% | 13.27% | n/a | -1.74 | 27.77% | 7.96e+04 |
| KS-F-04-n40 | REJECT_REGULARIZATION_UNSTABLE | 6.42% | 18.90% | n/a | -1.16 | 632.31% | 7.95e+04 |
