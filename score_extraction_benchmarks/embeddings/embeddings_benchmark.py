import csv
import os
import time
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from gensim.models import Word2Vec
from sentence_transformers import SentenceTransformer

def load_csv(path, name_col):
    data = []
    if not os.path.exists(path):
        return []
    with open(path, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            data.append(row)
    return data

class EmbeddingMatcher:
    def __init__(self, candidates, name_col):
        self.candidates = candidates
        self.name_col = name_col
        self.names = [c[name_col] for c in candidates]
        
    def prepare_tfidf(self):
        self.tfidf_vectorizer = TfidfVectorizer().fit(self.names)
        self.tfidf_matrix = self.tfidf_vectorizer.transform(self.names)
        
    def prepare_word2vec(self):
        # Very simple word2vec training on our names
        sentences = [name.lower().split() for name in self.names]
        self.w2v_model = Word2Vec(sentences, vector_size=100, window=5, min_count=1, workers=4)
        
        def get_avg_vec(tokens):
            vecs = [self.w2v_model.wv[t] for t in tokens if t in self.w2v_model.wv]
            if not vecs:
                return np.zeros(100)
            return np.mean(vecs, axis=0)
            
        self.w2v_matrix = np.array([get_avg_vec(s) for s in sentences])

    def prepare_bert(self):
        self.bert_model = SentenceTransformer('all-MiniLM-L6-v2')
        self.bert_matrix = self.bert_model.encode(self.names)

    def match_tfidf(self, query, top_k=3):
        query_vec = self.tfidf_vectorizer.transform([query])
        similarities = cosine_similarity(query_vec, self.tfidf_matrix).flatten()
        indices = np.argsort(similarities)[::-1][:top_k]
        return [(similarities[i], self.candidates[i]) for i in indices]

    def match_word2vec(self, query, top_k=3):
        tokens = query.lower().split()
        query_vec = [self.w2v_model.wv[t] for t in tokens if t in self.w2v_model.wv]
        if not query_vec:
            query_vec = np.zeros(100)
        else:
            query_vec = np.mean(query_vec, axis=0)
            
        similarities = cosine_similarity([query_vec], self.w2v_matrix).flatten()
        indices = np.argsort(similarities)[::-1][:top_k]
        return [(similarities[i], self.candidates[i]) for i in indices]

    def match_bert(self, query, top_k=3):
        query_vec = self.bert_model.encode([query])
        similarities = cosine_similarity(query_vec, self.bert_matrix).flatten()
        indices = np.argsort(similarities)[::-1][:top_k]
        return [(similarities[i], self.candidates[i]) for i in indices]

def run_benchmark(matcher, method_name, test_file, name_col, score_col, candidates):
    with open(test_file, 'r') as f:
        queries = [line.strip() for line in f if line.strip()]
    
    results = []
    match_func = getattr(matcher, f"match_{method_name}")
    
    # Create a lookup map for the full candidate list to retrieve scores by canonical name
    score_lookup = {str(c[name_col]).lower(): c[score_col] for c in candidates}
    
    for q in queries:
        start = time.time()
        # Predicting Top-k names using vector similarity
        matches = match_func(q, top_k=15) 
        latency = (time.time() - start) * 1000
        
        # Blindly select the first (highest similarity) predicted name
        top1_name = matches[0][1][name_col] if matches else "N/A"
        
        # Retrieve the score associated with that canonical name from the trusted list
        top1_score = score_lookup.get(top1_name.lower(), -1)
        
        top3_names = [m[1][name_col] for m in matches[:3]]
        
        results.append({
            "query": q,
            "top1_name": top1_name,
            "top1_score": top1_score,
            "comment": f"Matched using {method_name} vector similarity; score retrieved from DB",
            "top3_names": top3_names,
            "latency": latency
        })
    return results

if __name__ == "__main__":
    # Placeholder for direct run test
    pass
