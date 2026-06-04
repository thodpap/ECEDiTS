import csv
import os
import time
import numpy as np
from sklearn.feature_extraction.text import CountVectorizer
from sklearn.metrics.pairwise import cosine_similarity

def load_csv(path):
    data = []
    if not os.path.exists(path):
        return []
    with open(path, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            data.append(row)
    return data

class WorseEmbeddingMatcher:
    def __init__(self, candidates, name_col):
        self.candidates = candidates
        self.name_col = name_col
        self.names = [c[name_col] for c in candidates]
        
    def prepare_dumb_counts(self):
        """Method 1: Just count words, no IDF weighting."""
        self.vectorizer = CountVectorizer().fit(self.names)
        self.matrix = self.vectorizer.transform(self.names)
        
    def prepare_noisy_chars(self):
        """Method 2: Use character-level bigrams. Lots of noise!"""
        self.vectorizer = CountVectorizer(analyzer='char', ngram_range=(2, 2)).fit(self.names)
        self.matrix = self.vectorizer.transform(self.names)

    def prepare_brand_only(self):
        """Method 3: Intentionally ignore unique model numbers. 
        Only match on common brands like Intel, AMD, Nvidia."""
        # Use a regex that ONLY keeps brand-like words
        brands = ['intel', 'amd', 'nvidia', 'rtx', 'gtx', 'ryzen', 'core', 'apple', 'radeon']
        self.vectorizer = CountVectorizer(vocabulary=brands).fit(self.names)
        self.matrix = self.vectorizer.transform(self.names)

    def match(self, query, top_k=3):
        query_vec = self.vectorizer.transform([query])
        similarities = cosine_similarity(query_vec, self.matrix).flatten()
        indices = np.argsort(similarities)[::-1][:top_k]
        return [(similarities[i], self.candidates[i]) for i in indices]

def run_worse_benchmark(test_file, csv_path, name_col, score_col, mode='dumb_counts'):
    candidates = load_csv(csv_path)
    matcher = WorseEmbeddingMatcher(candidates, name_col)
    
    if mode == 'dumb_counts':
        matcher.prepare_dumb_counts()
    elif mode == 'brand_only':
        matcher.prepare_brand_only()
    else:
        matcher.prepare_noisy_chars()
        
    with open(test_file, 'r') as f:
        queries = [line.strip() for line in f if line.strip()]
    
    results = []
    for q in queries:
        start = time.time()
        matches = matcher.match(q, top_k=3)
        latency = (time.time() - start) * 1000
        
        top1_name = matches[0][1][name_col] if matches else "N/A"
        top1_score = matches[0][1][score_col] if matches else -1
        top3_names = [m[1][name_col] for m in matches]
        
        results.append({
            "query": q,
            "top1_name": top1_name,
            "top1_score": top1_score,
            "comment": f"Matched using {mode} (INTENTIONALLY WORSE)",
            "top3_names": top3_names,
            "latency": latency
        })
    return results

if __name__ == "__main__":
    # Test quickly if requested
    pass
