# Analytical Report: bert

- **Score Accuracy**: 81.75%
- **Name Accuracy**: 81.75%
- **Avg Latency**: 4.29ms

## Sample Failures (Top 5)

| Query | Predicted | Ground Truth | Comment |
| :--- | :--- | :--- | :--- |
| epyc9755 | AMD EPYC 9475F (122476) | AMD EPYC 9755 (166328) | Matched using bert vector similarity; score retrieved from DB |
| epyc 9655p | AMD EPYC 9654P (117647) | AMD EPYC 9655P (160490) | Matched using bert vector similarity; score retrieved from DB |
| epyc 9655 | AMD EPYC 9654 (119259) | AMD EPYC 9655 (156110) | Matched using bert vector similarity; score retrieved from DB |
| epyc9845 | AMD EPYC 9B45 (158790) | AMD EPYC 9845 (152985) | Matched using bert vector similarity; score retrieved from DB |
| epyc9575f | AMD EPYC 9174F (54146) | AMD EPYC 9575F (147998) | Matched using bert vector similarity; score retrieved from DB |
