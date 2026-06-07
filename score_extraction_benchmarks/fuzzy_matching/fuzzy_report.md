# Analytical Report: fuzzy

- **Score Accuracy**: 53.67%
- **Name Accuracy**: 53.67%
- **Avg Latency**: 0.41ms

## Sample Failures (Top 5)

| Query | Predicted | Ground Truth | Comment |
| :--- | :--- | :--- | :--- |
| epyc9755 | MT6755 (1278) | AMD EPYC 9755 (166328) | Fuzzy matched using token_sort_ratio |
| epyc 99965 | AMD Ryzen 9 9950X (65760) | AMD EPYC 9965 (160542) | Fuzzy matched using token_sort_ratio |
| epyc9655p | MT6755 (1278) | AMD EPYC 9655P (160490) | Fuzzy matched using token_sort_ratio |
| epyc9b45 | Intel N95 (5291) | AMD EPYC 9B45 (158790) | Fuzzy matched using token_sort_ratio |
| ryzenthreadripperpro9985wx | AMD Ryzen Threadripper 1920 (22066) | AMD Ryzen Threadripper PRO 9985WX (151377) | Fuzzy matched using token_sort_ratio |
