# Analytical Report: tfidf

- **Score Accuracy**: 39.00%
- **Name Accuracy**: 39.00%
- **Avg Latency**: 0.49ms

## Sample Failures (Top 5)

| Query | Predicted | Ground Truth | Comment |
| :--- | :--- | :--- | :--- |
| epyc9755 | 天玑900 (4259) | AMD EPYC 9755 (166328) | Matched using tfidf vector similarity; score retrieved from DB |
| epyc emedded 9755 | AMD EPYC 9755 (166328) | AMD EPYC Embedded 9755 (164010) | Matched using tfidf vector similarity; score retrieved from DB |
| epyc 99965 | AMD EPYC 9755 (166328) | AMD EPYC 9965 (160542) | Matched using tfidf vector similarity; score retrieved from DB |
| epyc9655p | 天玑900 (4259) | AMD EPYC 9655P (160490) | Matched using tfidf vector similarity; score retrieved from DB |
| epyc9b45 | 天玑900 (4259) | AMD EPYC 9B45 (158790) | Matched using tfidf vector similarity; score retrieved from DB |
