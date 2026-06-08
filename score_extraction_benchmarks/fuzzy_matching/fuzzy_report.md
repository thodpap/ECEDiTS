# Analytical Report: fuzzy

- **Score Accuracy**: 68.75%
- **Name Accuracy**: 68.75%
- **Avg Latency**: 0.40ms

## Sample Failures (Top 5)

| Query | Predicted | Ground Truth | Comment |
| :--- | :--- | :--- | :--- |
| epyc9755 | MT6755 (1278) | AMD EPYC 9755 (166328) | Fuzzy matched using token_sort_ratio |
| epyc 9655p | AMD EPYC 9655 (156110) | AMD EPYC 9655P (160490) | Fuzzy matched using token_sort_ratio |
| epyc 9b45 | AMD Sempron 145 (546) | AMD EPYC 9B45 (158790) | Fuzzy matched using token_sort_ratio |
| epyc9845 | SM8450 (4896) | AMD EPYC 9845 (152985) | Fuzzy matched using token_sort_ratio |
| ryzen threadripper pro 9985wx | AMD Ryzen Threadripper 9980X (143003) | AMD Ryzen Threadripper PRO 9985WX (151377) | Fuzzy matched using token_sort_ratio |
