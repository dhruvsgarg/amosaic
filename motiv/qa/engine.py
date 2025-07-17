# engine.py
import time
from bert_score import score as bert_score
from sentence_transformers import SentenceTransformer, util


class QAWorkflow:
    def __init__(self, parser, retriever, augmenter, answerer):
        self.parser = parser
        self.retriever = retriever
        self.augmenter = augmenter
        self.answerer = answerer
        self.embedding_model = SentenceTransformer("all-MiniLM-L6-v2")

    def evaluate_answer(self, prediction: str, ground_truth: str) -> dict:
        # Compute BERTScore
        P, R, F1 = bert_score([prediction], [ground_truth], lang="en", verbose=False)
        
        # Compute embedding cosine similarity
        pred_emb = self.embedding_model.encode(prediction, convert_to_tensor=True)
        ground_truth_emb = self.embedding_model.encode(ground_truth, convert_to_tensor=True)
        cosine_sim = util.cos_sim(pred_emb, ground_truth_emb).item()

        return {
            "bert_f1_score": round(F1.item(), 4),
            "embedding_cosine_similarity": round(cosine_sim, 4)
        }

    def run(self, query, ground_truth=None):
        latency = {}

        query_start = time.time()
        parsed = self.parser.parse(query)
        latency["parser"] = round(time.time() - query_start, 4)
        print("Parsed Query:", parsed)

        start = time.time()
        docs = self.retriever.retrieve(parsed)
        latency["retriever"] = round(time.time() - start, 4)
        print("Retrieved Documents:", docs)

        start = time.time()
        prompt = self.augmenter.augment(docs, parsed)
        latency["augmenter"] = round(time.time() - start, 4)
        print("Generated Prompt:", prompt)

        start = time.time()
        answer = self.answerer.answer(prompt)
        latency["answerer"] = round(time.time() - start, 4)
        print("Generated Answer:", answer)

        query_end = time.time()
        latency["total"] = round(query_end - query_start, 4)

        ground_truth = """Sprint's challenges included unifying customer data across web, mobile, and in-store; lacking a robust testing and analytics platform; improving online conversion and relevance; and centralizing test management. Adobe Marketing solved this by deploying Adobe Analytics and Adobe Target: Analytics unified high-value pages and customer journeys, while Target enabled rapid A/B and multivariate testing for data-driven optimizations. Adobe Professional Services guided planning, early wins, and company-wide adoption.
The “Equipment Protection Program” messaging test achieved the highest percentage lift (29%) with minimal effort—refining copy and layout on a high-traffic page. In contrast, optimizing the Easy Pay funnel and other key pages delivered an 18% average lift and a seven-figure ROI over time.
Thus, for a standalone, rapid return, the protection program test was most efficient. For sustained, large-scale impact, the ongoing funnel and conversion experiments provided the greatest aggregate benefit."""

        if ground_truth:
            score = self.evaluate_answer(answer, ground_truth)
            print("Evaluation:", score)
        print("Component Latency (s):", latency)

        return answer
