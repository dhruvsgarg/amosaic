from typing import List, Dict

class Augmenter:
    def augment(self, documents: List[Dict], parsed_query: Dict) -> str:
        raise NotImplementedError

class TemplateAugmenter(Augmenter):
    def augment(self, documents, parsed_query):
        context = "\n".join([f"### Document {i+1}:\n{doc['text']}" for i, doc in enumerate(documents)])
        question = " ".join(parsed_query['keywords'])
        return f"{context}\n\nQuestion: {question}\nAnswer:"

class RAGPromptAugmenter(Augmenter):
    def augment(self, documents, parsed_query):
        query = " ".join(parsed_query['keywords'])
        context_snippets = "\n---\n".join([doc['text'] for doc in documents])
        return f"You are answering based on the context below.\nContext:\n{context_snippets}\n\nQuery: {query}\nAnswer:"

class ColBERTPromptAugmenter(Augmenter):
    def augment(self, documents, parsed_query):
        query = parsed_query["query"]
        context_snippets = "\n---\n".join([doc["text"] for doc in documents])
        return f"You are answering based on the context below.\nContext: {context_snippets}\n\nQuery: {query}\nAnswer:"
