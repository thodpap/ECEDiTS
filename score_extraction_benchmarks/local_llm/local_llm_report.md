# Analytical Report: local_llm

- **Score Accuracy**: 54.33%
- **Name Accuracy**: 52.00%
- **Avg Latency**: 2408.62ms

## Sample Failures (Top 5)

| Query | Predicted | Ground Truth | Comment |
| :--- | :--- | :--- | :--- |
| epyc emedded 9755 | AMD Ryzen Embedded V2748 (17614) | AMD EPYC Embedded 9755 (164010) | The 'Epyc embedded 9755' corresponds to the AMD Ryzen Embedded V2748 (based on the closest match in naming conventions and performance score). The provided list does not explicitly mention 'Epyck', but 'V2748' is the highest-performing entry with a CPU Mark of **17614**, closely resembling the expected Epyc embedded series. |
| epyc 99965 | AMD Ryzen 9 9955HX3D (62747) | AMD EPYC 9965 (160542) | The 'Epyc' model is an AMD EPYC series CPU, and the closest match in the provided list is the **AMD Ryzen 9 9955HX3D** (likely a mislabeling or variant of the EPYC family given its high mark). The score for this entry is **62747**, which is significantly higher than other entries, suggesting it may be the intended match for 'Epyc 99965' if referring to a similar high-end model. |
| epyc9b45 | nan (None) | AMD EPYC 9B45 (158790) | The identifier 'epyc9b45' does not match any of the provided CPU names. The closest plausible match based on naming conventions (e.g., Ryzen 9 series with a numeric prefix) is **AMD Ryzen 9 9950X3D2** (score: 72619), assuming 'epyc' was intended to represent a variant like 'EPYC' or a typo for the 9-series model. However, no exact match exists in the list. (Unvalidated match) |
| epyc 9655 | AMD Ryzen 9 9950X3D (70167) | AMD EPYC 9655 (156110) | The 'Epyc 9655' corresponds to the AMD EPYC 9655 series, which is part of the **Zen 4** architecture. The closest match in the provided list (based on performance benchmarks and naming conventions) is the **Ryzen 9 9950X3D**, as it represents a high-end desktop CPU with similar Zen 4 architecture and 3D V-Cache technology, though it's not an EPYC. The next closest would be **Ryzen 9 9950X3D2** (higher score but likely a different model variant). Since the list does not explicitly include an 'Epyc' entry, I inferred the best match based on performance and architecture alignment. |
| epyc 98q45 | AMD EPYC 7763 (84492) | AMD EPYC 9845 (152985) | The 'epyc' variant in the list corresponds to AMD EPYC series. The closest match for 'Epyc 98q45' is likely a typo or misinterpretation of the model number, but 'AMD EPYC 7763' is the only entry with 'EPYC'. Given that '98Q45' could be a reference to a specific variant (e.g., socket/version), we assume it refers to the base EPYC 7000 series. The score is derived from the provided CPU Mark of 84,492 for AMD EPYC 7763. |
