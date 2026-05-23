# Score Extraction Benchmarks

This directory contains a benchmarking suite designed to evaluate different methods for extracting hardware benchmark scores from "messy" user-provided names. It compares several techniques ranging from simple fuzzy matching to advanced Large Language Models (LLMs) and Vector Embeddings.

## 🧪 Benchmarking Methods

1.  **Fuzzy String Matching**: Uses the `RapidFuzz` library to find the closest string match based on character similarity (specifically `token_sort_ratio`).
2.  **Local LLM (Ollama)**: Employs a locally running LLM (default: `ministral-3:3b` via Ollama) to first normalize the name and then pick the best match from a filtered list.
3.  **API LLM (Gemini)**: Uses the **Gemini 1.5 Flash** API for high-precision normalization and score extraction.
4.  **Embeddings**:
    *   **TF-IDF**: A classic statistical method that treats names as "bags of words" and measures similarity using cosine distance.
    *   **Word2Vec**: Uses word vectors trained on the hardware list to understand semantic relationships between model names.
    *   **BERT (Sentence Transformers)**: Uses a deep learning model (`all-MiniLM-L6-v2`) to create sophisticated numerical representations of names for semantic matching.

## 📊 Evaluation Metrics

The suite measures the performance of each method using the following metrics, prioritizing numerical score accuracy:

*   **Exact Score Match**: The percentage of queries where the benchmark score of the predicted model matches the ground truth score exactly. This is our primary measure of success.
*   **Name Match (Top-1)**: The percentage of queries where the method's first guess matches the ground truth name exactly.
*   **Top-3 Accuracy**: The percentage of queries where the correct model appears anywhere within the method's **top 3** suggestions.
*   **Mean Score Error**: The average numerical difference between the benchmark score of the predicted model and the score of the ground truth model.
    *   *Lower is better.*
    *   If the error is low, it means that even if the name isn't a perfect match, the system found a model with very similar performance.
*   **Latency**: The average time taken to process a single query, measured in milliseconds (ms).
    *   *Lower is better.*
    *   Critical for determining if a method is suitable for real-time use.

## 🚀 How to Run

To run the full benchmark and see the comparison table:

```bash
python3 score_extraction_benchmarks/run_all_benchmarks.py
```

### Requirements
- **Ollama**: Must be running locally for the Local LLM tests.
- **Python Packages**: `pandas`, `matplotlib`, `google-genai`, `sentence-transformers`, `rapidfuzz`, `scikit-learn`, `gensim`.

## 📁 Structure
- `local_llm/`: Logic for local model matching.
- `api_llm/`: Logic for Gemini API matching.
- `embeddings/`: Logic for TF-IDF, Word2Vec, and BERT.
- `fuzzy_matching/`: Logic for string similarity matching.
- `test_data/`: Contains the messy test inputs and ground truth CSVs.
- `results/`: Stores the final `benchmark_results.csv` and visualization plots.
