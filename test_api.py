import os
import sys
sys.path.append('score_extraction_benchmarks')
from api_llm.api_llm_benchmark import benchmark_api_llm

os.environ["GOOGLE_API_KEY"] = "AIzaSyBCbHbEwSEALu9eoKYWlrLk59_szlHorms"

cpu_test = "score_extraction_benchmarks/test_data/cpus_sample.txt"
cpu_csv = "score_extraction_benchmarks/benchmarks_source/passmark/cpu_benchmark_list.csv"

# Run only first 2 queries to test
with open(cpu_test, 'r') as f:
    all_q = f.readlines()
with open('test_sample.txt', 'w') as f:
    f.writelines(all_q[:2])

print("🚀 Testing Gemini 3.5 Flash Reasoning...")
results = benchmark_api_llm('test_sample.txt', cpu_csv, 'cpu', 'CPU Name', 'CPU Mark')
for r in results:
    print(f"Query: {r['query']} | Result: {r['top1_name']} | Score: {r['top1_score']}")
