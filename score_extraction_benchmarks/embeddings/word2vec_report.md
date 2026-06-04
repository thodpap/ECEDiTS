# Analytical Report: word2vec

- **Score Accuracy**: 87.50%
- **Name Accuracy**: 87.50%
- **Avg Latency**: 0.19ms

## Sample Failures (Top 5)

| Query | Predicted | Ground Truth | Comment |
| :--- | :--- | :--- | :--- |
| top tier ryzen 9 7000 | Ryzen 9 9950X3D2 (2600) | Ryzen 9 7950X3D (2003) | Matched using word2vec vector similarity; score retrieved from DB |
| Plus | Core Ultra 7 270K Plus (2482) | Core Ultra 5 250K Plus (1853) | Matched using word2vec vector similarity; score retrieved from DB |
| top tier ryzen 9 7000 | Ryzen 9 9950X3D2 (2600) | Ryzen 9 7950X3D (2003) | Matched using word2vec vector similarity; score retrieved from DB |
| High end 14th gen i9 | Core i9 11900 (812) | Core i9 14900 (2069) | Matched using word2vec vector similarity; score retrieved from DB |
| Geforce 4090 | GeForce MX550 (38596) | RTX 4090 (316301) | Matched using word2vec vector similarity; score retrieved from DB |
