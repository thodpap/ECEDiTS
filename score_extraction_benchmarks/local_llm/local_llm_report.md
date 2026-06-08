# Analytical Report: local_llm

- **Score Accuracy**: 97.25%
- **Name Accuracy**: 97.25%
- **Avg Latency**: 1096.25ms

## Sample Failures (Top 5)

| Query | Predicted | Ground Truth | Comment |
| :--- | :--- | :--- | :--- |
| ryzen threadripper pro 9985wx | AMD Ryzen Threadripper PRO 9995WX (173025) | AMD Ryzen Threadripper PRO 9985WX (151377) | Exact match on model number and suffix (WX) found for 'ryzen threadripper pro 9985wx'. |
| epyc9474f | AMD EPYC 9475F (122476) | AMD EPYC 9474F (102255) | Exact match found for 'epyc9474f' in the database snippet. |
| epyc 7662 | AMD EPYC 7663 (81717) | AMD EPYC 7662 (72298) | Exact match on model number and suffix (P) found for 'epyc 7663p'. |
| xeon w7-3565x | Intel Xeon w9-3575X (84959) | Intel Xeon w7-3565X (71140) | Exact match on model number and suffix (w7-3565X) found in the database. |
| epyc 7v12 | AMD EPYC 7R12 (48934) | AMD EPYC 7V12 (70622) | Exact match on model number '7V12' found in the database. |
