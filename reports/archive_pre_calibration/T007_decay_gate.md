# T007 decay-gate report

Frozen BOOK 5.5-5.7 thresholds, applied unchanged. Regenerate with
`python scripts/repro_p064.py --decay-gate` (full data:
`reports/T007_decay_gate.json`).

## Allow rates (measured)

| set | allowed |
|---|---:|
| clean_KS_AB | 20/20 |
| clean_KS_C | 0/10 |
| clean_KS_ABC_qualified | 20/30 |
| noise60_KS_ABC | 3/12 |
| noise40_KS_ABC | 1/12 |
| rejection_set_DE_all_plus_F_noise | 0/44 |
| clean_KS_F_expectation_mismatch | 10/10 |

## Notes

- Frozen BOOK 5.5-5.7 thresholds applied unchanged.
- KS-C clean 0/10: kernels have not decayed to 5% envelope inside the window (KS-C-09 tail passes, decay deadline 1.64 > 1.60).
- KS-F clean 10/10 allowed despite manifest expected_gate=reject: true kernels decay in-window, error <=1.2%, sensitivity ~0; KS-F noise variants rejected 8/8 via sensitivity.
- 60 dB allow rate is sensitivity-limited (3/12); the sensitivity flag is not selective (see reports/gk2_tuning.md).

## Per-fixture decisions

| fixture | status | kernel err | tail ratio | decay t | slope | sens | cond |
|---|---|---:|---:|---:|---:|---:|---:|
| KS-A-01 | EXTRAPOLATION_ALLOWED | 0.15% | 0.02% | 0.7 | -4.87 | 0.00% | 8.09e+04 |
| KS-A-02 | EXTRAPOLATION_ALLOWED | 0.45% | 0.00% | 0.4 | -4.73 | 0.01% | 7.97e+04 |
| KS-A-03 | EXTRAPOLATION_ALLOWED | 0.12% | 0.13% | 1.7 | -1.95 | 0.00% | 6.93e+04 |
| KS-A-04 | EXTRAPOLATION_ALLOWED | 0.11% | 0.02% | 1.4 | -2.43 | 0.00% | 6.26e+04 |
| KS-A-05 | EXTRAPOLATION_ALLOWED | 0.34% | 0.00% | 0.575 | -5.67 | 0.00% | 6.43e+04 |
| KS-A-06 | EXTRAPOLATION_ALLOWED | 0.17% | 0.02% | 1.05 | -3.25 | 0.00% | 7.38e+04 |
| KS-A-07 | EXTRAPOLATION_ALLOWED | 0.22% | 0.00% | 0.9 | -3.89 | 0.00% | 6.53e+04 |
| KS-A-08 | EXTRAPOLATION_ALLOWED | 0.16% | 0.02% | 1.4 | -2.43 | 0.00% | 2.26e+04 |
| KS-A-09 | EXTRAPOLATION_ALLOWED | 0.49% | 0.00% | 0.441 | -8.11 | 0.00% | 7.25e+04 |
| KS-A-10 | EXTRAPOLATION_ALLOWED | 0.12% | 0.10% | 2.05 | -1.62 | 0.00% | 1.99e+04 |
| KS-B-01 | EXTRAPOLATION_ALLOWED | 0.43% | 0.76% | 1.54 | -1.62 | 0.00% | 6.69e+04 |
| KS-B-02 | EXTRAPOLATION_ALLOWED | 0.98% | 0.38% | 0.755 | -2.43 | 0.00% | 8.01e+04 |
| KS-B-03 | EXTRAPOLATION_ALLOWED | 0.37% | 0.75% | 2.05 | -1.22 | 0.00% | 4.03e+04 |
| KS-B-04 | EXTRAPOLATION_ALLOWED | 0.45% | 0.28% | 1.22 | -1.94 | 0.01% | 5.46e+04 |
| KS-B-05 | EXTRAPOLATION_ALLOWED | 0.35% | 0.72% | 2.51 | -0.974 | 0.00% | 4.6e+04 |
| KS-B-06 | EXTRAPOLATION_ALLOWED | 0.48% | 0.11% | 0.945 | -2.16 | 0.01% | 5.61e+04 |
| KS-B-07 | EXTRAPOLATION_ALLOWED | 0.42% | 0.17% | 1.04 | -2.78 | 0.00% | 6.82e+04 |
| KS-B-08 | EXTRAPOLATION_ALLOWED | 0.35% | 0.10% | 0.635 | -3.25 | 0.00% | 6.09e+04 |
| KS-B-09 | EXTRAPOLATION_ALLOWED | 0.24% | 0.65% | 2.18 | -1.08 | 0.00% | 5.62e+04 |
| KS-B-10 | EXTRAPOLATION_ALLOWED | 0.32% | 0.38% | 1.75 | -1.39 | 0.00% | 3.64e+04 |
| KS-C-01 | REJECT_KERNEL_NOT_DECAYED | 0.30% | 13.14% | n/a | -0.917 | 0.08% | 8.45e+04 |
| KS-C-02 | REJECT_KERNEL_NOT_DECAYED | 0.27% | 24.62% | n/a | -0.377 | 0.03% | 8.29e+04 |
| KS-C-03 | REJECT_KERNEL_NOT_DECAYED | 0.52% | 8.03% | n/a | -1.28 | 0.12% | 8.57e+04 |
| KS-C-04 | REJECT_KERNEL_NOT_DECAYED | 0.94% | 18.89% | n/a | -0.389 | 0.17% | 8.59e+04 |
| KS-C-05 | REJECT_KERNEL_NOT_DECAYED | 1.53% | 7.84% | n/a | -0.95 | 0.26% | 8.05e+04 |
| KS-C-06 | REJECT_KERNEL_NOT_DECAYED | 1.51% | 19.23% | n/a | -0.552 | 0.23% | 8.74e+04 |
| KS-C-07 | REJECT_KERNEL_NOT_DECAYED | 0.62% | 9.40% | n/a | -1.18 | 0.17% | 8.55e+04 |
| KS-C-08 | REJECT_KERNEL_NOT_DECAYED | 0.15% | 27.43% | n/a | -0.352 | 0.05% | 8.02e+04 |
| KS-C-09 | REJECT_KERNEL_NOT_DECAYED | 0.81% | 3.34% | 1.64 | -1.9 | 0.21% | 8.39e+04 |
| KS-C-10 | REJECT_KERNEL_NOT_DECAYED | 0.33% | 7.79% | n/a | -0.882 | 0.10% | 8.09e+04 |
| KS-D-01 | REJECT_KERNEL_NOT_DECAYED | 0.01% | 100.00% | n/a | -1.85e-06 | 0.00% | 8.28e+04 |
| KS-D-02 | REJECT_KERNEL_NOT_DECAYED | 0.01% | 100.00% | n/a | -1.85e-06 | 0.00% | 7.18e+04 |
| KS-D-03 | REJECT_KERNEL_NOT_DECAYED | 0.00% | 100.00% | n/a | 5.85e-11 | 0.00% | 7.37e+04 |
| KS-D-04 | REJECT_KERNEL_NOT_DECAYED | 0.01% | 100.00% | n/a | -2.25e-06 | 0.00% | 5.95e+04 |
| KS-D-05 | REJECT_KERNEL_NOT_DECAYED | 0.00% | 100.00% | n/a | -3.05e-07 | 0.00% | 3.89e+04 |
| KS-D-06 | REJECT_KERNEL_NOT_DECAYED | 0.00% | 100.00% | n/a | -6.52e-11 | 0.00% | 8.37e+04 |
| KS-D-07 | REJECT_KERNEL_NOT_DECAYED | 0.01% | 100.00% | n/a | -1.35e-09 | 0.01% | 5.53e+04 |
| KS-D-08 | REJECT_KERNEL_NOT_DECAYED | 0.01% | 100.00% | n/a | -2.25e-06 | 0.00% | 4.8e+04 |
| KS-D-09 | REJECT_KERNEL_NOT_DECAYED | 0.00% | 100.00% | n/a | -1.85e-10 | 0.00% | 4.43e+04 |
| KS-D-10 | REJECT_KERNEL_NOT_DECAYED | 0.00% | 100.00% | n/a | -6.03e-10 | 0.00% | 6.22e+04 |
| KS-E-01 | REJECT_KERNEL_NOT_DECAYED | 0.01% | 84.33% | n/a | -0.0974 | 0.00% | 6.07e+04 |
| KS-E-02 | REJECT_KERNEL_NOT_DECAYED | 0.00% | 80.82% | n/a | -0.122 | 0.00% | 7.46e+04 |
| KS-E-03 | REJECT_KERNEL_NOT_DECAYED | 0.00% | 84.33% | n/a | -0.0649 | 0.00% | 1.93e+04 |
| KS-E-04 | REJECT_KERNEL_NOT_DECAYED | 0.00% | 84.33% | n/a | -0.0487 | 0.00% | 2.11e+04 |
| KS-E-05 | REJECT_KERNEL_NOT_DECAYED | 0.01% | 80.82% | n/a | -0.162 | 0.00% | 8.51e+04 |
| KS-E-06 | REJECT_KERNEL_NOT_DECAYED | 0.00% | 83.74% | n/a | -0.0811 | 0.00% | 3.54e+04 |
| KS-E-07 | REJECT_KERNEL_NOT_DECAYED | 0.00% | 84.33% | n/a | -0.0389 | 0.00% | 1.82e+04 |
| KS-E-08 | REJECT_KERNEL_NOT_DECAYED | 0.00% | 86.76% | n/a | -0.0541 | 0.00% | 1.73e+04 |
| KS-E-09 | REJECT_KERNEL_NOT_DECAYED | 0.00% | 75.29% | n/a | -0.108 | 0.00% | 6.39e+04 |
| KS-E-10 | REJECT_KERNEL_NOT_DECAYED | 0.00% | 89.26% | n/a | -0.0325 | 0.00% | 1.86e+04 |
| KS-F-01 | EXTRAPOLATION_ALLOWED | 0.43% | 0.28% | 1.05 | -3.94 | 0.00% | 9.06e+04 |
| KS-F-02 | EXTRAPOLATION_ALLOWED | 1.00% | 0.00% | 0.938 | -5.67 | 0.00% | 9.1e+04 |
| KS-F-03 | EXTRAPOLATION_ALLOWED | 0.42% | 0.29% | 1.57 | -2.6 | 0.00% | 9.02e+04 |
| KS-F-04 | EXTRAPOLATION_ALLOWED | 1.18% | 0.00% | 0.585 | -8.29 | 0.00% | 9.07e+04 |
| KS-F-05 | EXTRAPOLATION_ALLOWED | 0.54% | 0.08% | 1.35 | -3.21 | 0.00% | 8.98e+04 |
| KS-F-06 | EXTRAPOLATION_ALLOWED | 0.15% | 0.03% | 0.715 | -4.73 | 0.00% | 7.19e+04 |
| KS-F-07 | EXTRAPOLATION_ALLOWED | 0.44% | 0.00% | 0.41 | -5.16 | 0.00% | 7e+04 |
| KS-F-08 | EXTRAPOLATION_ALLOWED | 0.16% | 0.03% | 1.43 | -2.37 | 0.00% | 2.86e+04 |
| KS-F-09 | EXTRAPOLATION_ALLOWED | 1.00% | 0.00% | 0.76 | -7.01 | 0.00% | 9.11e+04 |
| KS-F-10 | EXTRAPOLATION_ALLOWED | 0.33% | 1.39% | 2.74 | -1.48 | 0.00% | 9.04e+04 |
| KS-A-01-n60 | REJECT_REGULARIZATION_UNSTABLE | 2.62% | 0.68% | 0.69 | 0.684 | 14.77% | 8.09e+04 |
| KS-A-01-n40 | REJECT_REGULARIZATION_UNSTABLE | 7.93% | 1.06% | 0.69 | 0.623 | 82.20% | 7.91e+04 |
| KS-A-02-n60 | REJECT_REGULARIZATION_UNSTABLE | 4.98% | 2.34% | 0.37 | 2.49 | 22.85% | 7.98e+04 |
| KS-A-02-n40 | REJECT_REGULARIZATION_UNSTABLE | 11.32% | 3.42% | 0.42 | 0.173 | 75.90% | 7.87e+04 |
| KS-A-03-n60 | REJECT_REGULARIZATION_UNSTABLE | 2.49% | 0.22% | 1.7 | -1.55 | 12.00% | 6.92e+04 |
| KS-A-03-n40 | REJECT_REGULARIZATION_UNSTABLE | 3.39% | 0.18% | 1.69 | -1.51 | 49.15% | 6.86e+04 |
| KS-A-04-n60 | EXTRAPOLATION_ALLOWED | 2.05% | 0.15% | 1.39 | -0.958 | 8.45% | 6.26e+04 |
| KS-A-04-n40 | REJECT_REGULARIZATION_UNSTABLE | 3.56% | 0.84% | 1.37 | 0.0288 | 15.14% | 6.22e+04 |
| KS-B-01-n60 | EXTRAPOLATION_ALLOWED | 2.93% | 0.75% | 1.54 | -1.56 | 9.95% | 6.69e+04 |
| KS-B-01-n40 | REJECT_REGULARIZATION_UNSTABLE | 9.93% | 4.72% | n/a | -0.0627 | 31.41% | 6.65e+04 |
| KS-B-02-n60 | REJECT_REGULARIZATION_UNSTABLE | 7.63% | 0.63% | 0.775 | -1.47 | 21.80% | 8.02e+04 |
| KS-B-02-n40 | REJECT_REGULARIZATION_UNSTABLE | 19.19% | 5.25% | n/a | 2.4 | 38.55% | 7.89e+04 |
| KS-B-03-n60 | EXTRAPOLATION_ALLOWED | 1.13% | 0.73% | 2.08 | -1.31 | 6.54% | 4.03e+04 |
| KS-B-03-n40 | EXTRAPOLATION_ALLOWED | 3.77% | 0.89% | 2.01 | -1.13 | 5.72% | 4.03e+04 |
| KS-B-04-n60 | REJECT_REGULARIZATION_UNSTABLE | 1.13% | 0.32% | 1.23 | -1.93 | 11.28% | 5.46e+04 |
| KS-B-04-n40 | REJECT_REGULARIZATION_UNSTABLE | 4.32% | 1.75% | 1.31 | 0.217 | 65.07% | 5.47e+04 |
| KS-C-01-n60 | REJECT_REGULARIZATION_UNSTABLE | 3.46% | 12.90% | n/a | -0.863 | 25.58% | 8.44e+04 |
| KS-C-01-n40 | REJECT_REGULARIZATION_UNSTABLE | 13.91% | 13.59% | n/a | -0.577 | 65.84% | 8.44e+04 |
| KS-C-02-n60 | REJECT_REGULARIZATION_UNSTABLE | 3.26% | 25.99% | n/a | -0.355 | 95.83% | 8.29e+04 |
| KS-C-02-n40 | REJECT_REGULARIZATION_UNSTABLE | 22.15% | 44.12% | n/a | 0.0307 | 48.77% | 8.17e+04 |
| KS-C-03-n60 | REJECT_REGULARIZATION_UNSTABLE | 2.06% | 7.21% | n/a | -1.45 | 37.61% | 8.57e+04 |
| KS-C-03-n40 | REJECT_REGULARIZATION_UNSTABLE | 18.29% | 11.52% | n/a | -0.842 | 60.77% | 8.47e+04 |
| KS-C-04-n60 | REJECT_REGULARIZATION_UNSTABLE | 2.59% | 19.10% | n/a | -0.377 | 49.81% | 8.59e+04 |
| KS-C-04-n40 | REJECT_REGULARIZATION_UNSTABLE | 14.62% | 28.55% | n/a | -0.213 | 77.40% | 8.6e+04 |
| KS-D-01-n60 | REJECT_KERNEL_NOT_DECAYED | 5.05% | 90.89% | n/a | -0.0959 | 7.95% | 8.28e+04 |
| KS-D-01-n40 | REJECT_REGULARIZATION_UNSTABLE | 12.30% | 97.99% | n/a | 0.271 | 232.41% | 8.23e+04 |
| KS-D-02-n60 | REJECT_KERNEL_NOT_DECAYED | 4.29% | 92.70% | n/a | -0.0713 | 5.02% | 7.18e+04 |
| KS-D-02-n40 | REJECT_REGULARIZATION_UNSTABLE | 6.11% | 88.26% | n/a | -0.12 | 24.85% | 7.13e+04 |
| KS-D-03-n60 | REJECT_KERNEL_NOT_DECAYED | 4.29% | 92.78% | n/a | -0.115 | 8.70% | 7.37e+04 |
| KS-D-03-n40 | REJECT_REGULARIZATION_UNSTABLE | 6.73% | 86.99% | n/a | -0.223 | 38.55% | 7.32e+04 |
| KS-D-04-n60 | REJECT_REGULARIZATION_UNSTABLE | 1.38% | 98.54% | n/a | -0.00693 | 19.45% | 5.96e+04 |
| KS-D-04-n40 | REJECT_REGULARIZATION_UNSTABLE | 6.01% | 88.87% | n/a | -0.187 | 39.67% | 5.95e+04 |
| KS-E-01-n60 | REJECT_KERNEL_NOT_DECAYED | 3.08% | 80.81% | n/a | -0.165 | 7.07% | 6.07e+04 |
| KS-E-01-n40 | REJECT_REGULARIZATION_UNSTABLE | 5.37% | 76.18% | n/a | -0.28 | 19.16% | 6.09e+04 |
| KS-E-02-n60 | REJECT_KERNEL_NOT_DECAYED | 3.12% | 77.09% | n/a | -0.192 | 3.44% | 7.45e+04 |
| KS-E-02-n40 | REJECT_REGULARIZATION_UNSTABLE | 7.61% | 69.99% | n/a | -0.403 | 113.02% | 7.42e+04 |
| KS-E-03-n60 | REJECT_REGULARIZATION_UNSTABLE | 1.53% | 82.98% | n/a | -0.081 | 138.82% | 1.92e+04 |
| KS-E-03-n40 | REJECT_KERNEL_NOT_DECAYED | 3.89% | 79.04% | n/a | -0.135 | 6.38% | 1.91e+04 |
| KS-E-04-n60 | REJECT_KERNEL_NOT_DECAYED | 1.34% | 83.43% | n/a | -0.0567 | 6.24% | 2.11e+04 |
| KS-E-04-n40 | REJECT_KERNEL_NOT_DECAYED | 4.46% | 78.02% | n/a | -0.113 | 7.44% | 2.11e+04 |
| KS-F-01-n60 | REJECT_REGULARIZATION_UNSTABLE | 26.23% | 2.70% | 1.13 | -0.797 | 260.79% | 9.07e+04 |
| KS-F-01-n40 | REJECT_REGULARIZATION_UNSTABLE | 93.35% | 82.79% | n/a | 0.709 | 1532.91% | 8.91e+04 |
| KS-F-02-n60 | REJECT_REGULARIZATION_UNSTABLE | 30.10% | 9.40% | n/a | 0.678 | 82.06% | 9.12e+04 |
| KS-F-02-n40 | REJECT_REGULARIZATION_UNSTABLE | 99.47% | 25.84% | n/a | -0.844 | 4890.83% | 9.03e+04 |
| KS-F-03-n60 | REJECT_REGULARIZATION_UNSTABLE | 9.50% | 1.90% | 1.49 | -0.81 | 202.69% | 9.02e+04 |
| KS-F-03-n40 | REJECT_REGULARIZATION_UNSTABLE | 33.69% | 8.92% | n/a | 0.45 | 1196.66% | 8.8e+04 |
| KS-F-04-n60 | REJECT_REGULARIZATION_UNSTABLE | 46.27% | 14.57% | n/a | 2.48 | 132.98% | 9.09e+04 |
| KS-F-04-n40 | REJECT_REGULARIZATION_UNSTABLE | 97.53% | 48.00% | n/a | 1.45 | 2580.83% | 9.04e+04 |
