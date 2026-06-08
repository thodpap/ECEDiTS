# Analytical Report: api_llm

- **Score Accuracy**: 99.25%
- **Name Accuracy**: 99.25%
- **Avg Latency**: 4025.42ms

## Sample Failures (Top 5)

| Query | Predicted | Ground Truth | Comment |
| :--- | :--- | :--- | :--- |
| xeon e5-2450 2.10 | Intel Xeon E5-2450 v2 @ 2.50GHz (9088) | Intel Xeon E5-2450 @ 2.10GHz (7604) | The user query 'xeon e5-2450' matches the E5-2450 series; the v2 variant is the closest canonical match provided in the database. |
| xeon e5410 2.33 | Intel Xeon E5-1410 v2 @ 2.80GHz (5568) | Intel Xeon E5410 @ 2.33GHz (2032) | LLM picked 'None' which was not in list. Falling back to heuristic #1. |
| xeon e5-2637 3.00 | Intel Xeon E5-2623 v3 @ 3.00GHz (6632) | Intel Xeon E5-2637 @ 3.00GHz (2978) | The user query 'xeon e5-2637 3.00' does not match the specific v2/v3/v4 variants of the 2637 in the list; the E5-2623 v3 is the closest match sharing the 3.00GHz base clock speed. |
