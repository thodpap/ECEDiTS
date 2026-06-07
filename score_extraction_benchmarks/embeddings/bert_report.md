# Analytical Report: bert

- **Score Accuracy**: 52.33%
- **Name Accuracy**: 52.33%
- **Avg Latency**: 4.75ms

## Sample Failures (Top 5)

| Query | Predicted | Ground Truth | Comment |
| :--- | :--- | :--- | :--- |
| epyc9755 | AMD EPYC 9475F (122476) | AMD EPYC 9755 (166328) | Matched using bert vector similarity; score retrieved from DB |
| epyc emedded 9755 | AMD EPYC 9754 Emb (115016) | AMD EPYC Embedded 9755 (164010) | Matched using bert vector similarity; score retrieved from DB |
| epyc 99965 | AMD EPYC 3451 (19532) | AMD EPYC 9965 (160542) | Matched using bert vector similarity; score retrieved from DB |
| epyc9655p | AMD EPYC 9454P (94689) | AMD EPYC 9655P (160490) | Matched using bert vector similarity; score retrieved from DB |
| epyc 9655 | AMD EPYC 9654 (119259) | AMD EPYC 9655 (156110) | Matched using bert vector similarity; score retrieved from DB |
