# Navigation & Code Task Experiment Report

**Date**: 2026-02-27T13:40:09.058923

**Conditions**: bare, concept_index

**Code tasks**: 4

**Code task runs**: 8


## 1. Index Build Costs

### concept_index
- Concepts: 15
- Files indexed: 162
- Cost: $5.6854
- Wall clock: 958.4s
- Tool calls: 57


## 2. Code Task Summary by Condition

| Condition | Verify Pass Rate | Mean Judge Score | Mean Correctness | Mean Completeness | Mean Quality | Mean Cost ($) | Mean Time (s) |
|-----------|-----------------|-----------------|-----------------|------------------|-------------|---------------|---------------|
| bare      |               0% |           0.891 |           0.850 |            0.900 |       0.938 |        0.2454 |          45.2 |
| concept_index |               0% |           0.613 |           0.800 |            0.800 |       0.175 |        0.6915 |          78.2 |

## 3. Code Task Pairwise Comparisons


### llm_judge_score

| Comparison | Mean A | Mean B | Δ% | p-value | Cohen's d | 95% CI |
|------------|--------|--------|-----|---------|-----------|--------|
| bare vs concept_index | 0.89 | 0.61 | -31.3% | 0.0017 | 5.35 | [-0.35, -0.21] |

### verification_passed

| Comparison | Mean A | Mean B | Δ% | p-value | Cohen's d | 95% CI |
|------------|--------|--------|-----|---------|-----------|--------|
| bare vs concept_index | 0.00 | 0.00 | N/A | N/A | N/A | [0.00, 0.00] |

### correctness_score

| Comparison | Mean A | Mean B | Δ% | p-value | Cohen's d | 95% CI |
|------------|--------|--------|-----|---------|-----------|--------|
| bare vs concept_index | 0.85 | 0.80 | -5.9% | 0.3600 | 0.71 | [-0.15, 0.05] |

### total_tool_calls

| Comparison | Mean A | Mean B | Δ% | p-value | Cohen's d | 95% CI |
|------------|--------|--------|-----|---------|-----------|--------|
| bare vs concept_index | 11.75 | 14.00 | +19.1% | 0.5060 | -0.51 | [-3.92, 8.42] |

### total_cost_usd

| Comparison | Mean A | Mean B | Δ% | p-value | Cohen's d | 95% CI |
|------------|--------|--------|-----|---------|-----------|--------|
| bare vs concept_index | 0.25 | 0.69 | +181.7% | 0.0009 | -5.20 | [0.33, 0.57] |

### wall_clock_secs

| Comparison | Mean A | Mean B | Δ% | p-value | Cohen's d | 95% CI |
|------------|--------|--------|-----|---------|-----------|--------|
| bare vs concept_index | 45.15 | 78.19 | +73.2% | 0.0349 | -1.93 | [9.29, 56.79] |

## 4. Per-Code-Task Breakdown

| Task | Type | Condition | Verify | Judge | Correct | Complete | Quality | Writes | Edits | Cost ($) | Time (s) |
|------|------|-----------|--------|-------|---------|----------|---------|--------|-------|----------|----------|
| ct1_part_negative_stock | bug_fix  | bare      |     0% | 0.875 |   0.800 |    0.900 |   0.950 |    0.0 |   1.0 |   0.1596 |     22.5 |
| ct1_part_negative_stock | bug_fix  | concept_index |     0% | 0.520 |   0.700 |    0.600 |   0.200 |    0.0 |   1.0 |   0.5372 |     72.9 |
| ct2_stock_purchase_price | bug_fix  | bare      |     0% | 0.915 |   0.900 |    0.900 |   0.950 |    0.0 |   1.0 |   0.2882 |     50.5 |
| ct2_stock_purchase_price | bug_fix  | concept_index |     0% | 0.650 |   0.800 |    0.900 |   0.200 |    0.0 |   2.0 |   0.7710 |     90.3 |
| ct3_part_api_filter  | feature  | bare      |     0% | 0.860 |   0.800 |    0.900 |   0.900 |    0.0 |   1.0 |   0.2442 |     66.1 |
| ct3_part_api_filter  | feature  | concept_index |     0% | 0.605 |   0.800 |    0.800 |   0.150 |    0.0 |   1.0 |   0.7209 |     91.7 |
| ct4_stock_days_since | feature  | bare      |     0% | 0.915 |   0.900 |    0.900 |   0.950 |    0.0 |   2.0 |   0.2897 |     41.6 |
| ct4_stock_days_since | feature  | concept_index |     0% | 0.675 |   0.900 |    0.900 |   0.150 |    0.0 |   3.0 |   0.7369 |     57.9 |

## 5. Complete Code Task Per-Run Data

| Task | Condition | Rep | Verify | Judge | Correct | Complete | Quality | Files | Writes | Edits | Cost ($) | Time (s) |
|------|-----------|-----|--------|-------|---------|----------|---------|-------|--------|-------|----------|----------|
| ct1_part_negative_stock | bare      | 0 |   FAIL | 0.875 |   0.800 |    0.900 |   0.950 |     1 |      0 |     1 |   0.1596 |     22.5 |
| ct1_part_negative_stock | concept_index | 0 |   FAIL | 0.520 |   0.700 |    0.600 |   0.200 |   162 |      0 |     1 |   0.5372 |     72.9 |
| ct2_stock_purchase_price | bare      | 0 |   FAIL | 0.915 |   0.900 |    0.900 |   0.950 |     1 |      0 |     1 |   0.2882 |     50.5 |
| ct2_stock_purchase_price | concept_index | 0 |   FAIL | 0.650 |   0.800 |    0.900 |   0.200 |   162 |      0 |     2 |   0.7710 |     90.3 |
| ct3_part_api_filter  | bare      | 0 |   FAIL | 0.860 |   0.800 |    0.900 |   0.900 |     1 |      0 |     1 |   0.2442 |     66.1 |
| ct3_part_api_filter  | concept_index | 0 |   FAIL | 0.605 |   0.800 |    0.800 |   0.150 |   162 |      0 |     1 |   0.7209 |     91.7 |
| ct4_stock_days_since | bare      | 0 |   FAIL | 0.915 |   0.900 |    0.900 |   0.950 |     1 |      0 |     2 |   0.2897 |     41.6 |
| ct4_stock_days_since | concept_index | 0 |   FAIL | 0.675 |   0.900 |    0.900 |   0.150 |   162 |      0 |     3 |   0.7369 |     57.9 |
