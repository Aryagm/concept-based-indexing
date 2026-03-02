# Navigation Efficiency Experiment Report

**Date**: 2026-02-27T12:09:06.352079

**Conditions**: bare, bottom_up, concept_index, top_down

**Questions**: 8

**Total runs**: 56


## 1. Summary by Condition

| Condition | Mean Tool Calls to 1st Target | Mean Total Tool Calls | Success Rate | Mean Cost ($) | Mean Wall Clock (s) |
|-----------|-------------------------------|----------------------|--------------|---------------|---------------------|
| bare      |                           8.1 |                 17.2 |         100% |        0.1385 |                63.1 |
| bottom_up |                           5.7 |                 10.3 |          94% |        0.1471 |                37.9 |
| concept_index |                           9.4 |                 20.5 |         100% |        0.1631 |                56.0 |
| top_down  |                           4.4 |                  7.5 |         100% |        0.2113 |                31.2 |

## 2. Pairwise Comparisons


### tool_calls_to_first_target

| Comparison | Mean A | Mean B | Δ% | p-value | Cohen's d | 95% CI |
|------------|--------|--------|-----|---------|-----------|--------|
| bare vs concept_index | 8.12 | 9.43 | +16.0% | 0.5026 | -0.26 | [-2.43, 5.04] |
| bare vs top_down | 8.12 | 4.42 | -45.6% | 0.0237 | 0.83 | [-6.67, -0.75] |
| bare vs bottom_up | 8.12 | 5.70 | -29.8% | 0.1862 | 0.49 | [-5.92, 1.07] |
| top_down vs bottom_up | 4.42 | 5.70 | +29.1% | 0.3148 | -0.47 | [-1.13, 3.69] |
| top_down vs concept_index | 4.42 | 9.43 | +113.5% | 0.0069 | -1.96 | [2.26, 7.76] |

### total_tool_calls

| Comparison | Mean A | Mean B | Δ% | p-value | Cohen's d | 95% CI |
|------------|--------|--------|-----|---------|-----------|--------|
| bare vs concept_index | 17.25 | 20.50 | +18.8% | 0.5338 | -0.27 | [-6.75, 13.25] |
| bare vs top_down | 17.25 | 7.50 | -56.5% | 0.0074 | 1.05 | [-16.17, -3.33] |
| bare vs bottom_up | 17.25 | 10.31 | -40.2% | 0.0819 | 0.64 | [-14.48, 0.60] |
| top_down vs bottom_up | 7.50 | 10.31 | +37.5% | 0.3113 | -0.37 | [-2.51, 8.14] |
| top_down vs concept_index | 7.50 | 20.50 | +173.3% | 0.0158 | -1.66 | [4.55, 21.45] |

### total_read_calls

| Comparison | Mean A | Mean B | Δ% | p-value | Cohen's d | 95% CI |
|------------|--------|--------|-----|---------|-----------|--------|
| bare vs concept_index | 6.06 | 8.12 | +34.0% | 0.4294 | -0.39 | [-2.87, 6.99] |
| bare vs top_down | 6.06 | 3.62 | -40.2% | 0.0929 | 0.62 | [-5.17, 0.30] |
| bare vs bottom_up | 6.06 | 3.50 | -42.3% | 0.1023 | 0.60 | [-5.54, 0.41] |
| top_down vs bottom_up | 3.62 | 3.50 | -3.4% | 0.9168 | 0.04 | [-2.45, 2.20] |
| top_down vs concept_index | 3.62 | 8.12 | +124.1% | 0.0874 | -1.05 | [-0.07, 9.07] |

### wasted_reads

| Comparison | Mean A | Mean B | Δ% | p-value | Cohen's d | 95% CI |
|------------|--------|--------|-----|---------|-----------|--------|
| bare vs concept_index | 2.94 | 5.00 | +70.2% | 0.3428 | -0.44 | [-2.04, 6.16] |
| bare vs top_down | 2.94 | 1.00 | -66.0% | 0.1068 | 0.60 | [-4.16, 0.29] |
| bare vs bottom_up | 2.94 | 2.25 | -23.4% | 0.6248 | 0.17 | [-3.41, 2.04] |
| top_down vs bottom_up | 1.00 | 2.25 | +125.0% | 0.1658 | -0.51 | [-0.44, 2.94] |
| top_down vs concept_index | 1.00 | 5.00 | +400.0% | 0.0590 | -1.37 | [0.50, 7.50] |

### target_precision

| Comparison | Mean A | Mean B | Δ% | p-value | Cohen's d | 95% CI |
|------------|--------|--------|-----|---------|-----------|--------|
| bare vs concept_index | 0.72 | 0.35 | -51.2% | 0.0162 | 1.15 | [-0.64, -0.10] |
| bare vs top_down | 0.72 | 0.57 | -20.7% | 0.2543 | 0.41 | [-0.40, 0.10] |
| bare vs bottom_up | 0.72 | 0.40 | -44.7% | 0.0215 | 0.86 | [-0.58, -0.06] |
| top_down vs bottom_up | 0.57 | 0.40 | -30.3% | 0.2374 | 0.43 | [-0.46, 0.11] |
| top_down vs concept_index | 0.57 | 0.35 | -38.4% | 0.1529 | 0.59 | [-0.51, 0.07] |

### success

| Comparison | Mean A | Mean B | Δ% | p-value | Cohen's d | 95% CI |
|------------|--------|--------|-----|---------|-----------|--------|
| bare vs concept_index | 1.00 | 1.00 | +0.0% | N/A | N/A | [0.00, 0.00] |
| bare vs top_down | 1.00 | 1.00 | +0.0% | N/A | N/A | [0.00, 0.00] |
| bare vs bottom_up | 1.00 | 0.94 | -6.2% | 0.3332 | 0.35 | [-0.18, 0.06] |
| top_down vs bottom_up | 1.00 | 0.94 | -6.2% | 0.3332 | 0.35 | [-0.18, 0.06] |
| top_down vs concept_index | 1.00 | 1.00 | +0.0% | N/A | N/A | [0.00, 0.00] |

### total_cost_usd

| Comparison | Mean A | Mean B | Δ% | p-value | Cohen's d | 95% CI |
|------------|--------|--------|-----|---------|-----------|--------|
| bare vs concept_index | 0.14 | 0.16 | +17.8% | 0.2872 | -0.45 | [-0.02, 0.07] |
| bare vs top_down | 0.14 | 0.21 | +52.6% | 0.0185 | -0.89 | [0.02, 0.13] |
| bare vs bottom_up | 0.14 | 0.15 | +6.2% | 0.7006 | -0.14 | [-0.03, 0.05] |
| top_down vs bottom_up | 0.21 | 0.15 | -30.4% | 0.0430 | 0.75 | [-0.12, -0.01] |
| top_down vs concept_index | 0.21 | 0.16 | -22.8% | 0.1264 | 0.55 | [-0.11, 0.01] |

### wall_clock_secs

| Comparison | Mean A | Mean B | Δ% | p-value | Cohen's d | 95% CI |
|------------|--------|--------|-----|---------|-----------|--------|
| bare vs concept_index | 63.11 | 56.03 | -11.2% | 0.7307 | 0.12 | [-46.84, 32.69] |
| bare vs top_down | 63.11 | 31.19 | -50.6% | 0.1040 | 0.61 | [-68.30, 4.47] |
| bare vs bottom_up | 63.11 | 37.93 | -39.9% | 0.2009 | 0.47 | [-62.35, 12.00] |
| top_down vs bottom_up | 31.19 | 37.93 | +21.6% | 0.3601 | -0.33 | [-7.46, 20.94] |
| top_down vs concept_index | 31.19 | 56.03 | +79.6% | 0.0350 | -1.21 | [4.81, 44.87] |

## 3. Per-Question Breakdown

| Question | Condition | Tool Calls to 1st | Total Calls | Success | Read Precision |
|----------|-----------|-------------------|-------------|---------|----------------|
| q1_part_model   | bare      |               3.5 |         9.0 |    100% |           1.00 |
| q1_part_model   | bottom_up |               3.0 |         7.5 |    100% |           1.00 |
| q1_part_model   | concept_index |               7.0 |        15.0 |    100% |           0.86 |
| q1_part_model   | top_down  |               3.0 |        10.5 |    100% |           1.00 |
| q2_part_api     | bare      |              14.5 |        27.5 |    100% |           0.81 |
| q2_part_api     | bottom_up |                 — |         5.5 |    100% |           0.00 |
| q2_part_api     | concept_index |                 — |         9.0 |    100% |           0.00 |
| q2_part_api     | top_down  |              10.0 |        13.5 |    100% |           0.44 |
| q3_stock_tracking | bare      |               2.5 |         3.5 |    100% |           1.00 |
| q3_stock_tracking | bottom_up |               3.0 |         4.0 |    100% |           1.00 |
| q3_stock_tracking | concept_index |               5.0 |         6.0 |    100% |           0.00 |
| q3_stock_tracking | top_down  |               3.0 |         4.0 |    100% |           1.00 |
| q4_permissions  | bare      |              11.5 |        31.0 |    100% |           0.17 |
| q4_permissions  | bottom_up |              11.5 |        34.0 |    100% |           0.16 |
| q4_permissions  | concept_index |              12.0 |        37.0 |    100% |           0.22 |
| q4_permissions  | top_down  |               4.0 |         7.0 |    100% |           0.40 |
| q5_notifications | bare      |               4.5 |        14.0 |    100% |           0.71 |
| q5_notifications | bottom_up |               4.0 |         6.5 |    100% |           0.58 |
| q5_notifications | concept_index |               8.0 |        33.0 |    100% |           0.38 |
| q5_notifications | top_down  |               4.5 |         5.5 |    100% |           0.58 |
| q6_report_labels | bare      |              13.5 |        33.5 |    100% |           0.38 |
| q6_report_labels | bottom_up |               7.0 |        10.0 |    100% |           0.45 |
| q6_report_labels | concept_index |              15.0 |        31.0 |    100% |           0.20 |
| q6_report_labels | top_down  |               4.5 |         9.0 |    100% |           0.78 |
| q7_frontend_part | bare      |               8.0 |         9.5 |    100% |           0.83 |
| q7_frontend_part | bottom_up |                 — |         6.5 |     50% |           0.00 |
| q7_frontend_part | concept_index |               8.0 |        15.0 |    100% |           0.67 |
| q7_frontend_part | top_down  |                 — |         5.0 |    100% |           0.00 |
| q8_plugin_system | bare      |               7.0 |        10.0 |    100% |           0.88 |
| q8_plugin_system | bottom_up |                 — |         8.5 |    100% |           0.00 |
| q8_plugin_system | concept_index |              11.0 |        18.0 |    100% |           0.50 |
| q8_plugin_system | top_down  |               5.0 |         5.5 |    100% |           0.38 |

## 4. Condition Comparison Summary

### Bare vs Concept Index

- **Bare** mean tool calls to first target: 8.1
- **Concept Index** mean tool calls to first target: 9.4
- **Bare** success rate: 100%
- **Concept Index** success rate: 100%

### Top-Down vs Bottom-Up (legacy)

- **Top-Down** mean tool calls to first target: 4.4
- **Bottom-Up** mean tool calls to first target: 5.7
- **Top-Down** success rate: 100%
- **Bottom-Up** success rate: 94%

## 5. Index Build Costs

### concept_index
- Concepts: 0
- Files indexed: 0
- Cost: $2.2313
- Wall clock: 434.4s
- Tool calls: 45

### top_down
- Concepts: 19
- Files indexed: 424
- Cost: $1.1108
- Wall clock: 350.0s
- Tool calls: 65

### bottom_up
- Concepts: 18
- Files indexed: 556
- Cost: $4.3696
- Wall clock: 1285.6s
- Tool calls: 204


## 6. Complete Per-Run Data

| Question | Condition | Rep | Tool→1st | Total | Reads | Wasted | Prec | Success | Cost ($) | Time (s) |
|----------|-----------|-----|----------|-------|-------|--------|------|---------|----------|----------|
| q1_part_model   | bare      | 0 |        4 |    11 |     3 |      0 | 1.00 |       Y |   0.1599 |     63.5 |
| q1_part_model   | bare      | 1 |        3 |     7 |     4 |      0 | 1.00 |       Y |   0.2209 |     42.2 |
| q1_part_model   | bottom_up | 0 |        3 |     8 |     3 |      0 | 1.00 |       Y |   0.1658 |     43.7 |
| q1_part_model   | bottom_up | 1 |        3 |     7 |     3 |      0 | 1.00 |       Y |   0.1814 |     48.6 |
| q1_part_model   | concept_index | 0 |        7 |    15 |     7 |      1 | 0.86 |       Y |   0.2122 |     75.4 |
| q1_part_model   | top_down  | 0 |        3 |    10 |     4 |      0 | 1.00 |       Y |   0.2810 |     63.3 |
| q1_part_model   | top_down  | 1 |        3 |    11 |     8 |      0 | 1.00 |       Y |   0.4203 |     62.1 |
| q2_part_api     | bare      | 0 |       17 |    25 |     5 |      1 | 0.80 |       Y |   0.0874 |     38.2 |
| q2_part_api     | bare      | 1 |       12 |    30 |    11 |      2 | 0.82 |       Y |   0.1946 |     60.4 |
| q2_part_api     | bottom_up | 0 |        — |     7 |     1 |      1 | 0.00 |       Y |   0.0861 |     23.4 |
| q2_part_api     | bottom_up | 1 |        — |     4 |     1 |      1 | 0.00 |       Y |   0.0638 |     17.6 |
| q2_part_api     | concept_index | 0 |        — |     9 |     1 |      1 | 0.00 |       Y |   0.1210 |     24.5 |
| q2_part_api     | top_down  | 0 |       10 |    24 |     9 |      1 | 0.89 |       Y |   0.1607 |     57.2 |
| q2_part_api     | top_down  | 1 |        — |     3 |     1 |      1 | 0.00 |       Y |   0.1457 |     17.2 |
| q3_stock_tracking | bare      | 0 |        2 |     3 |     1 |      0 | 1.00 |       Y |   0.0609 |     17.0 |
| q3_stock_tracking | bare      | 1 |        3 |     4 |     1 |      0 | 1.00 |       Y |   0.0612 |     14.8 |
| q3_stock_tracking | bottom_up | 0 |        3 |     4 |     1 |      0 | 1.00 |       Y |   0.0472 |     14.3 |
| q3_stock_tracking | bottom_up | 1 |        3 |     4 |     1 |      0 | 1.00 |       Y |   0.0471 |     14.6 |
| q3_stock_tracking | concept_index | 0 |        5 |     6 |     1 |      1 | 0.00 |       Y |   0.1080 |     22.6 |
| q3_stock_tracking | top_down  | 0 |        3 |     4 |     1 |      0 | 1.00 |       Y |   0.0555 |     13.0 |
| q3_stock_tracking | top_down  | 1 |        3 |     4 |     1 |      0 | 1.00 |       Y |   0.0540 |     12.5 |
| q4_permissions  | bare      | 0 |       13 |    30 |    12 |     10 | 0.17 |       Y |   0.1782 |     64.2 |
| q4_permissions  | bare      | 1 |       10 |    32 |    12 |     10 | 0.17 |       Y |   0.1967 |     98.3 |
| q4_permissions  | bottom_up | 0 |       12 |    30 |    12 |     10 | 0.17 |       Y |   0.2231 |     76.4 |
| q4_permissions  | bottom_up | 1 |       11 |    38 |    13 |     11 | 0.15 |       Y |   0.2880 |     93.8 |
| q4_permissions  | concept_index | 0 |       12 |    37 |    18 |     14 | 0.22 |       Y |   0.1959 |     76.4 |
| q4_permissions  | top_down  | 0 |        4 |     7 |     5 |      3 | 0.40 |       Y |   0.2776 |     35.2 |
| q4_permissions  | top_down  | 1 |        4 |     7 |     5 |      3 | 0.40 |       Y |   0.2876 |     33.5 |
| q5_notifications | bare      | 0 |        6 |    22 |     7 |      4 | 0.43 |       Y |   0.1240 |     54.8 |
| q5_notifications | bare      | 1 |        3 |     6 |     2 |      0 | 1.00 |       Y |   0.0807 |    319.3 |
| q5_notifications | bottom_up | 0 |        4 |     7 |     4 |      2 | 0.50 |       Y |   0.1763 |     34.5 |
| q5_notifications | bottom_up | 1 |        4 |     6 |     3 |      1 | 0.67 |       Y |   0.1119 |     20.0 |
| q5_notifications | concept_index | 0 |        8 |    33 |    16 |     10 | 0.38 |       Y |   0.1684 |     86.6 |
| q5_notifications | top_down  | 0 |        5 |     7 |     3 |      1 | 0.67 |       Y |   0.1347 |     26.9 |
| q5_notifications | top_down  | 1 |        4 |     4 |     2 |      1 | 0.50 |       Y |   0.1738 |     20.2 |
| q6_report_labels | bare      | 0 |        5 |    25 |    16 |     14 | 0.12 |       Y |   0.1785 |     61.3 |
| q6_report_labels | bare      | 1 |       22 |    42 |    11 |      4 | 0.64 |       Y |   0.2131 |     72.2 |
| q6_report_labels | bottom_up | 0 |        8 |     9 |     4 |      2 | 0.50 |       Y |   0.1605 |     43.5 |
| q6_report_labels | bottom_up | 1 |        6 |    11 |     5 |      3 | 0.40 |       Y |   0.1857 |     62.3 |
| q6_report_labels | concept_index | 0 |       15 |    31 |    10 |      8 | 0.20 |       Y |   0.2258 |     77.6 |
| q6_report_labels | top_down  | 0 |        5 |     6 |     3 |      1 | 0.67 |       Y |   0.2098 |     36.1 |
| q6_report_labels | top_down  | 1 |        4 |    12 |     9 |      1 | 0.89 |       Y |   0.3734 |     44.6 |
| q7_frontend_part | bare      | 0 |        9 |    11 |     3 |      1 | 0.67 |       Y |   0.0545 |     21.7 |
| q7_frontend_part | bare      | 1 |        7 |     8 |     2 |      0 | 1.00 |       Y |   0.1215 |     19.3 |
| q7_frontend_part | bottom_up | 0 |        — |     8 |     2 |      2 | 0.00 |       Y |   0.1248 |     22.6 |
| q7_frontend_part | bottom_up | 1 |        — |     5 |     1 |      1 | 0.00 |       N |   0.1101 |     19.2 |
| q7_frontend_part | concept_index | 0 |        8 |    15 |     6 |      2 | 0.67 |       Y |   0.0985 |     34.3 |
| q7_frontend_part | top_down  | 0 |        — |     6 |     1 |      1 | 0.00 |       Y |   0.1959 |     20.1 |
| q7_frontend_part | top_down  | 1 |        — |     4 |     1 |      1 | 0.00 |       Y |   0.1801 |     15.2 |
| q8_plugin_system | bare      | 0 |        9 |    11 |     3 |      0 | 1.00 |       Y |   0.1140 |     31.5 |
| q8_plugin_system | bare      | 1 |        5 |     9 |     4 |      1 | 0.75 |       Y |   0.1695 |     30.8 |
| q8_plugin_system | bottom_up | 0 |        — |     9 |     1 |      1 | 0.00 |       Y |   0.2198 |     42.6 |
| q8_plugin_system | bottom_up | 1 |        — |     8 |     1 |      1 | 0.00 |       Y |   0.1621 |     29.8 |
| q8_plugin_system | concept_index | 0 |       11 |    18 |     6 |      3 | 0.50 |       Y |   0.1751 |     50.8 |
| q8_plugin_system | top_down  | 0 |        — |     4 |     1 |      1 | 0.00 |       Y |   0.1990 |     19.9 |
| q8_plugin_system | top_down  | 1 |        5 |     7 |     4 |      1 | 0.75 |       Y |   0.2323 |     22.0 |
