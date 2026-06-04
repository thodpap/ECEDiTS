# Analytical Report: bert

- **Score Accuracy**: 78.75%
- **Name Accuracy**: 78.75%
- **Avg Latency**: 2.93ms

## Sample Failures (Top 5)

| Query | Predicted | Ground Truth | Comment |
| :--- | :--- | :--- | :--- |
| Intel Core i9 14900KF | Core i9 12900KF (1463) | Core i9 14900KF (2071) | Matched using bert vector similarity; score retrieved from DB |
| top tier ryzen 9 7000 | Ryzen 9 7900 (1657) | Ryzen 9 7950X3D (2003) | Matched using bert vector similarity; score retrieved from DB |
| top tier ryzen 9 7000 | Ryzen 9 7900 (1657) | Ryzen 9 7950X3D (2003) | Matched using bert vector similarity; score retrieved from DB |
| High end 14th gen i9 | Core i9 11900 (812) | Core i9 14900 (2069) | Matched using bert vector similarity; score retrieved from DB |
| 13900 | Core i9 13900KF (1896) | Core i9 13900 (2060) | Matched using bert vector similarity; score retrieved from DB |
