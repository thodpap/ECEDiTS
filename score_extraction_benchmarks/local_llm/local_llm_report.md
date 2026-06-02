# Analytical Report: local_llm

- **Score Accuracy**: 90.00%
- **Name Accuracy**: 86.67%
- **Avg Latency**: 1191.48ms

## Sample Failures (Top 5)

| Query | Predicted | Ground Truth | Comment |
| :--- | :--- | :--- | :--- |
| Apple M2 Max 12 Core 3680 MHz | Apple M2 Pro 12 Core 3480 MHz (26691) | Apple M2 Max 12 Core 3680 MHz (26851) | The 'Apple M2 Max 12 Core 3680 MHz' entry matches the 'Apple M2 Pro 12 Core 3480 MHz' entry in the list by CPU core count (12 cores) and is the closest in performance score (26851 vs. 26691). The M2 Max is generally considered more powerful than the M2 Pro due to its higher clock speed and additional features (e.g., more GPU cores, Neural Engine), but since the M2 Pro is listed with a 12-core CPU, it is the best available match in this dataset. |
| Intel 300 | Qualcomm Technologies, Inc KONA-IOT (6752) | Intel 300 (7251) | The closest match to 'Intel 300' in terms of naming convention and numerical score is not explicitly listed in the provided data. However, the highest-scoring Qualcomm chip with a similar numerical prefix is 'KONA-IOT' (6752) and 'KONA' (5714). Since 'Intel 300' is not directly present, the most plausible candidate based on naming patterns (e.g., 'Intel 300' could imply a mid-range or entry-level series) is not explicitly identifiable. If we assume a hypothetical naming convention where 'Intel 300' refers to a series like 'Intel 300 Series' (e.g., a CPU model from Qualcomm's 'KONA' series), the best match would be 'KONA' (5714) as it is the highest-scoring non-IOT variant. |
| AMD A10-9700 | AMD A6-3600 APU (1765) | AMD A10-9700 (3563) | The 'AMD A10-9700' is an APU (Accelerated Processing Unit) from AMD's mobile/desktop lineup, typically featuring integrated graphics. The closest match in the provided list is the 'AMD A6-3600 APU' (score: 1765), as it is the only APU listed and shares the same '97xx' naming convention pattern (though the exact model number differs). The 'A10' series is generally higher-end than the 'A6' series, but no exact match exists in the dataset. |
| Intel 300 | Odin based on Qualcomm Technologies, Inc SM8350 (6434) | Intel 300 (7251) | The closest match to 'Intel 300' in terms of naming convention and Qualcomm-based CPU scores is 'Odin' (SM8350) with a score of 6434, as it follows a naming pattern resembling 'Intel' (Odin) and has a high score among the provided list. |
| AMD A10-7700K APU | N/A (-1) | AMD A10-7700K APU (3188) | No candidates found |
