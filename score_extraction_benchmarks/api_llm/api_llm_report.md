# Analytical Report: api_llm

- **Score Accuracy**: 96.00%
- **Name Accuracy**: 96.00%
- **Avg Latency**: 4290.55ms

## Sample Failures (Top 5)

| Query | Predicted | Ground Truth | Comment |
| :--- | :--- | :--- | :--- |
| epyc 99965 | AMD EPYC 9655 (156110) | AMD EPYC 9965 (160542) | The query 'epyc 99965' appears to be a typo for the high-end EPYC 9005 series; 9655 is the closest match in generation and naming convention. |
| epyc935 | AMD EPYC 9354 (73240) | AMD EPYC 9535 (114528) | The query 'epyc935' is a partial match for the EPYC 935x series; AMD EPYC 9354 is the closest canonical match. |
| epyc9357f | AMD EPYC 9354 (73240) | AMD EPYC 9375F (95768) | The requested model 'epyc9357f' does not exist in the provided database; 'AMD EPYC 9354' is the closest match in the EPYC 9004 series generation. |
| epyc 9725f | AMD EPYC 9575F (147998) | AMD EPYC 9275F (84620) | The requested EPYC 9725F does not exist in the provided database; the EPYC 9575F is the closest match within the same generation and performance tier. |
| xeon 6774x | Intel Xeon 676X (90312) | Intel Xeon 674X (84536) | The query '6774x' is not an exact match; 'Intel Xeon 676X' is the closest generational and tier-based match from the provided list. |
