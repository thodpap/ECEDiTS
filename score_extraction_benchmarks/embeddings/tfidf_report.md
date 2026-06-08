# Analytical Report: tfidf

- **Score Accuracy**: 82.75%
- **Name Accuracy**: 82.75%
- **Avg Latency**: 0.69ms

## Sample Failures (Top 5)

| Query | Predicted | Ground Truth | Comment |
| :--- | :--- | :--- | :--- |
| epyc9755 | 天玑900 (4259) | AMD EPYC 9755 (166328) | Matched using tfidf vector similarity; score retrieved from DB |
| epyc9845 | 天玑900 (4259) | AMD EPYC 9845 (152985) | Matched using tfidf vector similarity; score retrieved from DB |
| epyc9575f | 天玑900 (4259) | AMD EPYC 9575F (147998) | Matched using tfidf vector similarity; score retrieved from DB |
| epyc9555p | 天玑900 (4259) | AMD EPYC 9555P (135990) | Matched using tfidf vector similarity; score retrieved from DB |
| epyc9j14 | 天玑900 (4259) | AMD EPYC 9J14 (124637) | Matched using tfidf vector similarity; score retrieved from DB |
