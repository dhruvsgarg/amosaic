from typing import List, Dict
from rank_bm25 import BM25Okapi
import os
import pymupdf  # PyMuPDF
from transformers import AutoTokenizer, AutoModel, T5Tokenizer, T5EncoderModel
import torch
import numpy as np
from sentence_transformers import SentenceTransformer
from ragatouille import RAGPretrainedModel

class Retriever:
    def retrieve(self, parsed_query: Dict) -> List[Dict]:
        raise NotImplementedError

class BM25Retriever(Retriever):
    def __init__(self):
        current_dir = os.path.dirname(os.path.abspath(__file__))
        pdf_folder = os.path.join(current_dir, "..", "pdfs")
        self.documents = self.load_documents(pdf_folder)
        self.tokenized_docs = [doc.lower().split() for doc in self.documents]
        self.bm25 = BM25Okapi(self.tokenized_docs)

    def load_documents(self, folder):
        docs = []
        for filename in os.listdir(folder):
            if filename.endswith(".pdf"):
                path = os.path.join(folder, filename)
                text = ""
                try:
                    with pymupdf.open(path) as doc:
                        for page in doc:
                            text += page.get_text("text")
                    docs.append(text)
                except Exception as e:
                    print(f"Failed to read {filename}: {e}")
        return docs

    def retrieve(self, parsed_query):
        keywords = parsed_query.get("keywords", [])
        scores = self.bm25.get_scores(keywords)
        top_k = sorted(enumerate(scores), key=lambda x: x[1], reverse=True)[:1]
        return [{"doc_id": i, "text": self.documents[i], "score": score} for i, score in top_k]

# Changed transformers version from 4.52.3 to 4.34.1 to support colbertv2.0
class ColBERTRetriever(Retriever):
    def __init__(self, index_root="colbert/indexes", index_name="case_study_docs", top_k=1):
        self.index_root = index_root
        self.index_name = index_name
        self.top_k = top_k

        self.index_path = os.path.join(index_root, index_name)
        os.makedirs(self.index_path, exist_ok=True)

        self.docs = self.load_documents(os.path.join(os.path.dirname(__file__), "../pdfs"))

        # Initialize RAG model (this automatically picks up an existing index if available)
        self.retriever = RAGPretrainedModel.from_pretrained(
            "colbert-ir/colbertv2.0",
        )

        index_file = os.path.join(self.index_root, self.index_name, "index.faiss")
        if not os.path.exists(index_file):
            print("Index not found. Creating index...")
            self.retriever.index(
                collection=self.docs,
                index_name=self.index_name,
                overwrite_index=True,
            )
        else:
            print(f"Index found at {index_file}. Ready to retrieve.")

    def load_documents(self, folder):
        docs = []
        for filename in os.listdir(folder):
            if filename.endswith(".pdf"):
                path = os.path.join(folder, filename)
                text = ""
                try:
                    with pymupdf.open(path) as doc:
                        for page in doc:
                            text += page.get_text("text")
                    docs.append(text.strip().replace('\n', ' '))
                except Exception as e:
                    print(f"Failed to read {filename}: {e}")
        return docs

    def retrieve(self, parsed_query):
        query = parsed_query["query"]
        results = self.retriever.search(query, k=5)      # Retrieve top 10 chunks not documents

        return [
            {
                "doc_id": r["document_id"],
                "text": r["content"],  # <-- updated from "text" to "content"
                "score": r["score"],
                "rank": r["rank"],
                "metadata": r.get("document_metadata", {})  # optional metadata if available
            }
            for r in results
        ]

class T5XLRetriever(Retriever):
    def __init__(self, top_k=1):
        self.tokenizer = T5Tokenizer.from_pretrained("google/t5-v1_1-xl")
        self.model = T5EncoderModel.from_pretrained("google/t5-v1_1-xl")
        self.documents = self.load_documents(os.path.join(os.path.dirname(__file__), "../pdfs"))
        self.embeddings = self.embed_documents(self.documents)
        self.top_k = top_k

    def load_documents(self, folder):
        docs = []
        for filename in os.listdir(folder):
            if filename.endswith(".pdf"):
                path = os.path.join(folder, filename)
                print(f"Going to read document: {path}")
                text = ""
                try:
                    with pymupdf.open(path) as doc:
                        for page in doc:
                            text += page.get_text("text")
                    docs.append(text)
                except Exception as e:
                    print(f"Failed to read {filename}: {e}")
        return docs

    def embed_documents(self, docs):
        embeddings = []
        for doc in docs:
            inputs = self.tokenizer(doc, return_tensors="pt", truncation=True, max_length=512)
            with torch.no_grad():
                output = self.model(**inputs)
                doc_embedding = output.last_hidden_state.mean(dim=1)
            embeddings.append(doc_embedding.squeeze(0))  # shape: [2048]
        return torch.stack(embeddings)

    def retrieve(self, parsed_query):
        query_embedding = torch.tensor(parsed_query["embedding"]).squeeze(0)
        scores = torch.matmul(self.embeddings, query_embedding)
        k = min(self.top_k, scores.shape[0])
        top_k = torch.topk(scores, k=k)
        return [{"doc_id": idx.item(), "text": self.documents[idx], "score": score.item()}
                for idx, score in zip(top_k.indices, top_k.values)]


class SBERTRetriever(Retriever):
    def __init__(self, top_k=1):
        self.model = SentenceTransformer("all-mpnet-base-v2")
        self.documents = self.load_documents(os.path.join(os.path.dirname(__file__), "../pdfs"))
        self.embeddings = self.model.encode(self.documents)
        self.top_k = top_k

    def load_documents(self, folder):
        docs = []
        for filename in os.listdir(folder):
            if filename.endswith(".pdf"):
                path = os.path.join(folder, filename)
                print(f"Reading: {path}")
                text = ""
                try:
                    with pymupdf.open(path) as doc:
                        for page in doc:
                            text += page.get_text("text")
                    docs.append(text)
                except Exception as e:
                    print(f"Failed to read {filename}: {e}")
        return docs

    def retrieve(self, parsed_query):
        query_embedding = parsed_query["embedding"]
        scores = np.dot(self.embeddings, query_embedding)
        top_k = np.argsort(scores)[::-1][:self.top_k]
        return [{"doc_id": i, "text": self.documents[i], "score": scores[i]} for i in top_k]
    
class ColBERTApproxRetriever(Retriever):
    def __init__(self, top_k=1):
        self.tokenizer = AutoTokenizer.from_pretrained("bert-base-uncased")
        self.model = AutoModel.from_pretrained("bert-base-uncased")
        self.model.eval()
        self.top_k = top_k

        self.documents = self.load_documents(os.path.join(os.path.dirname(__file__), "../pdfs"))
        self.embeddings = self.embed_documents(self.documents)

    def load_documents(self, folder):
        docs = []
        for filename in os.listdir(folder):
            if filename.endswith(".pdf"):
                path = os.path.join(folder, filename)
                print(f"Reading: {path}")
                try:
                    text = ""
                    with pymupdf.open(path) as doc:
                        for page in doc:
                            text += page.get_text("text")
                    docs.append(text)
                except Exception as e:
                    print(f"Failed to read {filename}: {e}")
        return docs

    def embed_documents(self, docs):
        doc_embeddings = []
        for doc in docs:
            tokens = self.tokenizer(doc[:512], return_tensors="pt", truncation=True, padding=True)
            with torch.no_grad():
                outputs = self.model(**tokens)
            token_embeddings = outputs.last_hidden_state.squeeze(0)  # [seq_len, dim]
            doc_embeddings.append(token_embeddings)
        return doc_embeddings  # list of [seq_len, dim] tensors

    def maxsim(self, doc_emb, query_emb):
        # Normalize both
        q_norm = query_emb / query_emb.norm(dim=1, keepdim=True)
        d_norm = doc_emb / doc_emb.norm(dim=1, keepdim=True)

        sim_matrix = torch.matmul(q_norm, d_norm.T)  # [q_len, d_len]
        max_sim = sim_matrix.max(dim=1).values       # Max over doc tokens per query token
        return max_sim.sum().item()                  # ColBERT Late Interaction score

    def retrieve(self, parsed_query):
        query_emb = parsed_query["token_embeddings"]
        scores = [self.maxsim(doc_emb, query_emb) for doc_emb in self.embeddings]
        top_k = np.argsort(scores)[::-1][:self.top_k]
        return [
            {"doc_id": i, "text": self.documents[i], "score": scores[i]}
            for i in top_k
        ]