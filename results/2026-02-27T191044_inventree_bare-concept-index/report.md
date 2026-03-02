# Navigation & Code Task Experiment Report

**Date**: 2026-02-27T14:51:33.276301

**Conditions**: bare, concept_index

**Code tasks**: 6

**Code task runs**: 12


## 1. Index Build Costs

### concept_index
- Concepts: 0
- Files indexed: 0
- Cost: $1.4562
- Wall clock: 294.8s
- Tool calls: 35


## 2. Code Task Summary by Condition

| Condition | Verify Pass Rate | Mean Judge Score | Mean Correctness | Mean Completeness | Mean Quality | Mean Cost ($) | Mean Time (s) |
|-----------|-----------------|-----------------|-----------------|------------------|-------------|---------------|---------------|
| bare      |               0% |           0.580 |           0.525 |            0.517 |       0.717 |        0.7732 |         190.5 |
| concept_index |               0% |           0.507 |           0.442 |            0.458 |       0.642 |        0.6457 |         130.7 |

## 3. Code Task Pairwise Comparisons


### llm_judge_score

| Comparison | Mean A | Mean B | Δ% | p-value | Cohen's d | 95% CI |
|------------|--------|--------|-----|---------|-----------|--------|
| bare vs concept_index | 0.58 | 0.51 | -12.6% | 0.6979 | 0.23 | [-0.43, 0.29] |

### verification_passed

| Comparison | Mean A | Mean B | Δ% | p-value | Cohen's d | 95% CI |
|------------|--------|--------|-----|---------|-----------|--------|
| bare vs concept_index | 0.00 | 0.00 | N/A | N/A | N/A | [0.00, 0.00] |

### correctness_score

| Comparison | Mean A | Mean B | Δ% | p-value | Cohen's d | 95% CI |
|------------|--------|--------|-----|---------|-----------|--------|
| bare vs concept_index | 0.53 | 0.44 | -15.9% | 0.6664 | 0.26 | [-0.45, 0.28] |

### total_tool_calls

| Comparison | Mean A | Mean B | Δ% | p-value | Cohen's d | 95% CI |
|------------|--------|--------|-----|---------|-----------|--------|
| bare vs concept_index | 55.83 | 28.67 | -48.7% | 0.0080 | 1.94 | [-43.02, -11.32] |

### total_cost_usd

| Comparison | Mean A | Mean B | Δ% | p-value | Cohen's d | 95% CI |
|------------|--------|--------|-----|---------|-----------|--------|
| bare vs concept_index | 0.77 | 0.65 | -16.5% | 0.4834 | 0.42 | [-0.47, 0.22] |

### wall_clock_secs

| Comparison | Mean A | Mean B | Δ% | p-value | Cohen's d | 95% CI |
|------------|--------|--------|-----|---------|-----------|--------|
| bare vs concept_index | 190.53 | 130.71 | -31.4% | 0.2570 | 0.70 | [-156.39, 36.75] |

## 4. Per-Code-Task Breakdown

| Task | Type | Condition | Verify | Judge | Correct | Complete | Quality | Writes | Edits | Cost ($) | Time (s) |
|------|------|-----------|--------|-------|---------|----------|---------|--------|-------|----------|----------|
| ct1_part_negative_stock | bug_fix  | bare      |     0% | 0.430 |   0.400 |    0.300 |   0.600 |    0.0 |   1.0 |   0.4696 |    121.9 |
| ct1_part_negative_stock | bug_fix  | concept_index |     0% | 0.430 |   0.400 |    0.300 |   0.600 |    0.0 |   1.0 |   0.2496 |     49.1 |
| ct2_stock_purchase_price | bug_fix  | bare      |     0% | 0.305 |   0.200 |    0.200 |   0.550 |    0.0 |   3.0 |   1.0983 |    196.2 |
| ct2_stock_purchase_price | bug_fix  | concept_index |     0% | 0.565 |   0.400 |    0.500 |   0.850 |    0.0 |   3.0 |   0.9193 |    202.7 |
| ct3_part_api_filter  | feature  | bare      |     0% | 0.795 |   0.750 |    0.800 |   0.850 |    0.0 |   1.0 |   0.5431 |    136.1 |
| ct3_part_api_filter  | feature  | concept_index |     0% | 0.810 |   0.750 |    0.850 |   0.850 |    0.0 |   1.0 |   0.7179 |    102.0 |
| ct4_stock_days_since | feature  | bare      |     0% | 0.895 |   0.850 |    0.900 |   0.950 |    0.0 |   2.0 |   0.5088 |    127.2 |
| ct4_stock_days_since | feature  | concept_index |     0% | 0.915 |   0.900 |    0.900 |   0.950 |    0.0 |   2.0 |   0.3832 |     68.5 |
| ct5_low_stock_notification | feature  | bare      |     0% | 0.210 |   0.150 |    0.100 |   0.400 |    0.0 |   1.0 |   1.2572 |    388.3 |
| ct5_low_stock_notification | feature  | concept_index |     0% | 0.000 |   0.000 |    0.000 |   0.000 |    0.0 |   0.0 |   0.7374 |    173.3 |
| ct6_part_active_builds | feature  | bare      |     0% | 0.845 |   0.800 |    0.800 |   0.950 |    0.0 |   5.0 |   0.7622 |    173.6 |
| ct6_part_active_builds | feature  | concept_index |     0% | 0.320 |   0.200 |    0.200 |   0.600 |    0.0 |   3.0 |   0.8667 |    188.6 |

## 5. Complete Code Task Per-Run Data

| Task | Condition | Rep | Verify | Judge | Correct | Complete | Quality | Files | Writes | Edits | Cost ($) | Time (s) |
|------|-----------|-----|--------|-------|---------|----------|---------|-------|--------|-------|----------|----------|
| ct1_part_negative_stock | bare      | 0 |   FAIL | 0.430 |   0.400 |    0.300 |   0.600 |     1 |      0 |     1 |   0.4696 |    121.9 |
| ct1_part_negative_stock | concept_index | 0 |   FAIL | 0.430 |   0.400 |    0.300 |   0.600 |     1 |      0 |     1 |   0.2496 |     49.1 |
| ct2_stock_purchase_price | bare      | 0 |   FAIL | 0.305 |   0.200 |    0.200 |   0.550 |     3 |      0 |     3 |   1.0983 |    196.2 |
| ct2_stock_purchase_price | concept_index | 0 |   FAIL | 0.565 |   0.400 |    0.500 |   0.850 |     3 |      0 |     3 |   0.9193 |    202.7 |
| ct3_part_api_filter  | bare      | 0 |   FAIL | 0.795 |   0.750 |    0.800 |   0.850 |     1 |      0 |     1 |   0.5431 |    136.1 |
| ct3_part_api_filter  | concept_index | 0 |   FAIL | 0.810 |   0.750 |    0.850 |   0.850 |     1 |      0 |     1 |   0.7179 |    102.0 |
| ct4_stock_days_since | bare      | 0 |   FAIL | 0.895 |   0.850 |    0.900 |   0.950 |     1 |      0 |     2 |   0.5088 |    127.2 |
| ct4_stock_days_since | concept_index | 0 |   FAIL | 0.915 |   0.900 |    0.900 |   0.950 |     1 |      0 |     2 |   0.3832 |     68.5 |
| ct5_low_stock_notification | bare      | 0 |   FAIL | 0.210 |   0.150 |    0.100 |   0.400 |     1 |      0 |     1 |   1.2572 |    388.3 |
| ct5_low_stock_notification | concept_index | 0 |   FAIL | 0.000 |   0.000 |    0.000 |   0.000 |     0 |      0 |     0 |   0.7374 |    173.3 |
| ct6_part_active_builds | bare      | 0 |   FAIL | 0.845 |   0.800 |    0.800 |   0.950 |     2 |      0 |     5 |   0.7622 |    173.6 |
| ct6_part_active_builds | concept_index | 0 |   FAIL | 0.320 |   0.200 |    0.200 |   0.600 |     1 |      0 |     3 |   0.8667 |    188.6 |
