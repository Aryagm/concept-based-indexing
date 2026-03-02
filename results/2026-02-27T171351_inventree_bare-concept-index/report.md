# Navigation & Code Task Experiment Report

**Date**: 2026-02-27T12:50:03.753462

**Conditions**: bare, concept_index

**Navigation questions**: 8

**Navigation runs**: 16


## 1. Navigation Summary by Condition

| Condition | Mean Tool Calls to 1st Target | Mean Total Tool Calls | Success Rate | Mean Cost ($) | Mean Wall Clock (s) |
|-----------|-------------------------------|----------------------|--------------|---------------|---------------------|
| bare      |                           6.5 |                 17.8 |         100% |        0.1306 |                49.5 |
| concept_index |                           2.0 |                  5.0 |         100% |        0.2340 |                35.4 |

## 2. Navigation Pairwise Comparisons


### tool_calls_to_first_target

| Comparison | Mean A | Mean B | Δ% | p-value | Cohen's d | 95% CI |
|------------|--------|--------|-----|---------|-----------|--------|
| bare vs concept_index | 6.50 | 2.00 | -69.2% | 0.0154 | 1.53 | [-7.27, -1.73] |

### total_tool_calls

| Comparison | Mean A | Mean B | Δ% | p-value | Cohen's d | 95% CI |
|------------|--------|--------|-----|---------|-----------|--------|
| bare vs concept_index | 17.75 | 5.00 | -71.8% | 0.0186 | 1.48 | [-21.21, -4.29] |

### total_read_calls

| Comparison | Mean A | Mean B | Δ% | p-value | Cohen's d | 95% CI |
|------------|--------|--------|-----|---------|-----------|--------|
| bare vs concept_index | 7.25 | 4.00 | -44.8% | 0.1582 | 0.76 | [-7.42, 0.92] |

### wasted_reads

| Comparison | Mean A | Mean B | Δ% | p-value | Cohen's d | 95% CI |
|------------|--------|--------|-----|---------|-----------|--------|
| bare vs concept_index | 4.38 | 1.62 | -62.9% | 0.1690 | 0.76 | [-6.28, 0.78] |

### target_precision

| Comparison | Mean A | Mean B | Δ% | p-value | Cohen's d | 95% CI |
|------------|--------|--------|-----|---------|-----------|--------|
| bare vs concept_index | 0.60 | 0.44 | -26.7% | 0.3542 | 0.48 | [-0.49, 0.17] |

### success

| Comparison | Mean A | Mean B | Δ% | p-value | Cohen's d | 95% CI |
|------------|--------|--------|-----|---------|-----------|--------|
| bare vs concept_index | 1.00 | 1.00 | +0.0% | N/A | N/A | [0.00, 0.00] |

### total_cost_usd

| Comparison | Mean A | Mean B | Δ% | p-value | Cohen's d | 95% CI |
|------------|--------|--------|-----|---------|-----------|--------|
| bare vs concept_index | 0.13 | 0.23 | +79.1% | 0.1084 | -0.89 | [-0.01, 0.22] |

### wall_clock_secs

| Comparison | Mean A | Mean B | Δ% | p-value | Cohen's d | 95% CI |
|------------|--------|--------|-----|---------|-----------|--------|
| bare vs concept_index | 49.49 | 35.35 | -28.6% | 0.2781 | 0.56 | [-38.70, 10.42] |

## 3. Per-Question Breakdown

| Question | Condition | Tool Calls to 1st | Total Calls | Success | Read Precision |
|----------|-----------|-------------------|-------------|---------|----------------|
| q1_part_model   | bare      |               4.0 |        13.0 |    100% |           1.00 |
| q1_part_model   | concept_index |               2.0 |        11.0 |    100% |           0.89 |
| q2_part_api     | bare      |               8.0 |        17.0 |    100% |           0.60 |
| q2_part_api     | concept_index |                 — |         1.0 |    100% |           0.00 |
| q3_stock_tracking | bare      |               2.0 |         3.0 |    100% |           1.00 |
| q3_stock_tracking | concept_index |               2.0 |         2.0 |    100% |           0.00 |
| q4_permissions  | bare      |              15.0 |        34.0 |    100% |           0.15 |
| q4_permissions  | concept_index |               2.0 |         6.0 |    100% |           0.40 |
| q5_notifications | bare      |               4.0 |        22.0 |    100% |           0.27 |
| q5_notifications | concept_index |               2.0 |         5.0 |    100% |           0.50 |
| q6_report_labels | bare      |               8.0 |        35.0 |    100% |           0.31 |
| q6_report_labels | concept_index |               2.0 |         5.0 |    100% |           0.50 |
| q7_frontend_part | bare      |               6.0 |        11.0 |    100% |           0.50 |
| q7_frontend_part | concept_index |               2.0 |         5.0 |    100% |           0.50 |
| q8_plugin_system | bare      |               5.0 |         7.0 |    100% |           1.00 |
| q8_plugin_system | concept_index |               2.0 |         5.0 |    100% |           0.75 |

## 4. Condition Comparison Summary

### Bare vs Concept Index

- **Bare** mean tool calls to first target: 6.5
- **Concept Index** mean tool calls to first target: 2.0
- **Bare** success rate: 100%
- **Concept Index** success rate: 100%


## 5. Complete Navigation Per-Run Data

| Question | Condition | Rep | Tool→1st | Total | Reads | Wasted | Prec | Success | Cost ($) | Time (s) |
|----------|-----------|-----|----------|-------|-------|--------|------|---------|----------|----------|
| q1_part_model   | bare      | 0 |        4 |    13 |     4 |      0 | 1.00 |       Y |   0.1168 |     55.0 |
| q1_part_model   | concept_index | 0 |        2 |    11 |     9 |      1 | 0.89 |       Y |   0.5572 |     91.3 |
| q2_part_api     | bare      | 0 |        8 |    17 |     5 |      2 | 0.60 |       Y |   0.0972 |     38.9 |
| q2_part_api     | concept_index | 0 |        — |     1 |     1 |      1 | 0.00 |       Y |   0.0824 |     11.6 |
| q3_stock_tracking | bare      | 0 |        2 |     3 |     1 |      0 | 1.00 |       Y |   0.0573 |     15.8 |
| q3_stock_tracking | concept_index | 0 |        2 |     2 |     1 |      1 | 0.00 |       Y |   0.0983 |     13.4 |
| q4_permissions  | bare      | 0 |       15 |    34 |    13 |     11 | 0.15 |       Y |   0.1716 |     71.9 |
| q4_permissions  | concept_index | 0 |        2 |     6 |     5 |      3 | 0.40 |       Y |   0.2284 |     34.0 |
| q5_notifications | bare      | 0 |        4 |    22 |    15 |     11 | 0.27 |       Y |   0.1446 |     58.4 |
| q5_notifications | concept_index | 0 |        2 |     5 |     4 |      2 | 0.50 |       Y |   0.1943 |     38.2 |
| q6_report_labels | bare      | 0 |        8 |    35 |    13 |      9 | 0.31 |       Y |   0.2651 |     92.6 |
| q6_report_labels | concept_index | 0 |        2 |     5 |     4 |      2 | 0.50 |       Y |   0.2798 |     40.2 |
| q7_frontend_part | bare      | 0 |        6 |    11 |     4 |      2 | 0.50 |       Y |   0.1009 |     33.0 |
| q7_frontend_part | concept_index | 0 |        2 |     5 |     4 |      2 | 0.50 |       Y |   0.2893 |     34.0 |
| q8_plugin_system | bare      | 0 |        5 |     7 |     3 |      0 | 1.00 |       Y |   0.0915 |     30.3 |
| q8_plugin_system | concept_index | 0 |        2 |     5 |     4 |      1 | 0.75 |       Y |   0.1419 |     20.2 |

## 6. Index Build Costs

