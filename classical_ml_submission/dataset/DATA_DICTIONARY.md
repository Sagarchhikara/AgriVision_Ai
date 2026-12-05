# Data dictionary: `crop_health_dataset.csv`

Rows: **10,000**. Each row is one simulated plant inspection. Synthetic data, generated with a fixed random seed (42) from a causal simulation of weather, crop management and disease.

`wet` is a latent N(0,1) 'wet spell' factor shared by rainfall, humidity, soil moisture and temperature, so those columns are correlated. `s` ∈ [0,1] is the percentile rank of latent severity among diseased plants; symptom intensity `i` = 0.4 + 0.6·s for diseased plants and 0 for healthy ones. `type_factor` scales symptoms by disease type, shrunk towards 1 by type_factor_strength = 0 (0 = all types alike).

> **This is synthetic data.** Model scores on it measure how well a model recovers the generator's rules, not real-world field performance.

| Column | Type / units | Observed range | Missing | Meaning | How it was generated |
| --- | --- | --- | --- | --- | --- |
| `inspection_id` | ID | 1 – 10000 | 0.0% | Row identifier (not a feature). | Sequential. |
| `crop` | categorical | corn, grape, pepper, potato, tomato | 0.0% | Crop inspected. | Sampled: tomato .25, potato .20, pepper .15, corn .20, grape .20. |
| `growth_stage` | categorical | flowering, fruiting, seedling, vegetative | 0.0% | Phenological stage. | Sampled: seedling .15, vegetative .35, flowering .25, fruiting .25. |
| `irrigation_type` | categorical | drip, flood, rainfed, sprinkler | 5.2% | Irrigation method. | Sampled: drip .35, sprinkler .25, flood .15, rainfed .25. Raises soil moisture; sprinkler wets leaves (+risk). 5% MCAR missing. |
| `nitrogen_level` | categorical | high, low, medium | 0.0% | Soil nitrogen status. | Sampled low .25 / medium .50 / high .25. Low N causes yellowing and low greenness in healthy plants (confounder); high N slightly raises risk (dense canopy). |
| `temperature_c` | float, °C | 7.8 – 55 | 5.0% | Mean air temperature over the last 7 days. | 24 − 2·wet + N(0,4), clipped 6–40. Risk peaks near 22 °C (bell curve). 5% MCAR missing; sensor spikes at 55. |
| `humidity_pct` | float, % | 20 – 100 | 5.3% | Mean relative humidity, last 7 days. | 65 + 12·wet + N(0,8), clipped 20–100. Raises risk. 5% MCAR missing. |
| `rainfall_mm_7d` | float, mm | 0 – 480 | 0.0% | Rainfall over the last 7 days. | exp(2.3 + 0.9·wet + N(0,0.6)) − 3, clipped 0–250. Raises risk. Sensor spikes at 480. |
| `soil_moisture_pct` | float, % vol. | 3 – 98 | 4.9% | Volumetric soil moisture. | 28 + 6·wet + irrigation offset (+4·wet if rainfed) + N(0,6), clipped 3–60. Dry soil causes wilting (confounder). 5% MCAR; spikes at 98. |
| `soil_ph` | float | 4.5 – 8.5 | 5.2% | Soil pH. | N(6.5, 0.6), clipped 4.5–8.5. Pure noise feature (no causal effect). 5% MCAR missing. |
| `days_since_sowing` | int, days | 5 – 130 | 0.0% | Crop age. | Uniform within the stage's window (seedling 5–25 … fruiting 70–130). |
| `spot_coverage_pct` | float, % leaf area | 0 – 35 | 0.0% | Leaf area covered by spots. | Diseased: 1 + 30·i·type_factor + N(0, 0.075). Healthy: ~|N(0,1.5)|, or U(2,35) for 40% of healthy plants with pest damage (confounder). |
| `lesion_count` | int | 0 – 150 | 0.0% | Visible lesions on the sampled leaf. | Poisson(1 + 20·i·type_factor) if diseased, Poisson(12) pest-damaged, Poisson(1) healthy. Spikes at 150. |
| `yellowing_pct` | float, % leaf area | 2.1 – 36.1 | 0.0% | Chlorotic (yellow) leaf area. | N-status base (low 16, med 6, high 3) + 4 + 16·i·type_factor + N(0, 0.09) if diseased / N(0, 1.5) if healthy, clipped 0–90. Low nitrogen is a confounder. |
| `wilting_score` | int, 0–5 | -0 – 5 | 0.0% | Wilting on a 0–5 scale. | round(max(0,(25 − soil_moisture)/5) + 2.5·i (×1 late blight) + noise (sd 0.012 diseased / 0.2 healthy)), clipped 0–5. Dry soil is a confounder. |
| `leaf_greenness_index` | float, SPAD-like | 24.9 – 51.2 | 0.0% | Chlorophyll / greenness reading. | 46 + N offset (low −7, high +4) − 0.22·yellowing − 6·i + N(0, 0.0525) if diseased / N(0, 0.875) if healthy, clipped 15–65. |
| `days_since_last_fungicide` | int, days | 0 – 120 | 5.1% | Days since last fungicide spray. | 30% never sprayed recently: U(60,120); else Exp(mean 15) clipped 0–120. Protection exp(−d/10) lowers risk. 5% MCAR missing. |
| `disease_present` | binary target (Task A) | 0 – 1 | 0.0% | 1 = disease present at inspection. | Bernoulli(sigmoid(1.3·risk − b)), b calibrated to ~38% positives; then 0.3% of labels flipped (label noise). |
| `severity` | ordinal target (Task B) | high, low, medium | 62.2% | low / medium / high, only where disease_present = 1. | Latent severity = 0.8·z(risk) + 0.06·days_infected + N(0,0.7), cut at the 45th/80th percentiles of diseased plants; 0.3% shifted to an adjacent class; empty for healthy rows. |

Missing values in `severity` are structural (healthy plants), not MCAR.
