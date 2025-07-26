from typing import Dict
from transformers import AutoTokenizer, AutoModel, T5Tokenizer, T5EncoderModel
from sentence_transformers import SentenceTransformer
import torch

class Parser:
    def parse(self, query: str) -> Dict:
        raise NotImplementedError

class DistilBERTParser(Parser):
    def __init__(self):
        self.tokenizer = AutoTokenizer.from_pretrained("distilbert-base-uncased")
        self.model = AutoModel.from_pretrained("distilbert-base-uncased")

    def parse(self, query):
        inputs = self.tokenizer(query, return_tensors="pt")
        outputs = self.model(**inputs)
        embedding = outputs.last_hidden_state.mean(dim=1).detach().numpy()
        keywords = query.lower().split()[:50]
        return {"embedding": embedding, "keywords": keywords}

class T5XLParser(Parser):
    def __init__(self):
        self.tokenizer = T5Tokenizer.from_pretrained("google/t5-v1_1-xl")
        self.model = T5EncoderModel.from_pretrained("google/t5-v1_1-xl")

    def parse(self, query):
        inputs = self.tokenizer(query, return_tensors="pt")
        outputs = self.model(**inputs)
        embedding = outputs.last_hidden_state.mean(dim=1).detach().numpy()
        keywords = query.lower().split()[:50]
        return {"embedding": embedding, "keywords": keywords}

class SBERTParser(Parser):
    def __init__(self):
        self.model = SentenceTransformer("all-mpnet-base-v2")

    def parse(self, query):
        embedding = self.model.encode(query)
        keywords = query.lower().split()[:50]
        return {"embedding": embedding, "keywords": keywords}

class ColBERTApproxParser(Parser):
    def __init__(self):
        self.tokenizer = AutoTokenizer.from_pretrained("bert-base-uncased")
        self.model = AutoModel.from_pretrained("bert-base-uncased")
        self.model.eval()

    def parse(self, query):
        tokens = self.tokenizer(query, return_tensors="pt", truncation=True, padding=True)
        with torch.no_grad():
            outputs = self.model(**tokens)
        # Token embeddings shape: [1, seq_len, dim]
        token_embeddings = outputs.last_hidden_state.squeeze(0)  # shape: [seq_len, dim]
        return {
            "tokens": tokens,
            "token_embeddings": token_embeddings,
            "keywords": query.lower().split()[:50]
        }

class ColBERTParser(Parser):
    def parse(self, query):
        return {"query": query.strip()}

class T5BaseParser(Parser):
    def parse(self, query):
        return {"keywords": query.lower().split()[:4]}