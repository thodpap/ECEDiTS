# Analytical Report: tfidf

- **Score Accuracy**: 92.50%
- **Name Accuracy**: 92.50%
- **Avg Latency**: 0.31ms

## Sample Failures (Top 5)

| Query | Predicted | Ground Truth | Comment |
| :--- | :--- | :--- | :--- |
| top tier ryzen 9 7000 | Ryzen 7 7700 (1051) | Ryzen 9 7950X3D (2003) | Matched using tfidf vector similarity; score retrieved from DB |
| top tier ryzen 9 7000 | Ryzen 7 7700 (1051) | Ryzen 9 7950X3D (2003) | Matched using tfidf vector similarity; score retrieved from DB |
| High end 14th gen i9 | Core i9 10900K (714) | Core i9 14900 (2069) | Matched using tfidf vector similarity; score retrieved from DB |
| SUPER | RTX 4070 SUPER (206598) | RTX 4070 Ti SUPER (237068) | Matched using tfidf vector similarity; score retrieved from DB |
| XT | RX 7900 XT (203754) | RX 7700 XT (132843) | Matched using tfidf vector similarity; score retrieved from DB |
