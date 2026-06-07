# Analytical Report: word2vec

- **Score Accuracy**: 32.33%
- **Name Accuracy**: 32.33%
- **Avg Latency**: 1.69ms

## Sample Failures (Top 5)

| Query | Predicted | Ground Truth | Comment |
| :--- | :--- | :--- | :--- |
| epyc9755 | 天玑900 (4259) | AMD EPYC 9755 (166328) | Matched using word2vec vector similarity; score retrieved from DB |
| epyc emedded 9755 | AMD EPYC 9755 (166328) | AMD EPYC Embedded 9755 (164010) | Matched using word2vec vector similarity; score retrieved from DB |
| epyc 99965 | Rockchip rk3326 evb board (549) | AMD EPYC 9965 (160542) | Matched using word2vec vector similarity; score retrieved from DB |
| epyc9655p | 天玑900 (4259) | AMD EPYC 9655P (160490) | Matched using word2vec vector similarity; score retrieved from DB |
| epyc9b45 | 天玑900 (4259) | AMD EPYC 9B45 (158790) | Matched using word2vec vector similarity; score retrieved from DB |
