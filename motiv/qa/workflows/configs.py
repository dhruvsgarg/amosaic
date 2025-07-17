from components.parser import DistilBERTParser, T5XLParser, ColBERTParser, SBERTParser, ColBERTApproxParser
from components.retriever import BM25Retriever, ColBERTRetriever, T5XLRetriever, SBERTRetriever, ColBERTApproxRetriever
from components.augmenter import TemplateAugmenter, RAGPromptAugmenter, ColBERTPromptAugmenter
from components.answerer import GPT35Answerer, GPT4Answerer, ClaudeAnswerer, FallThroughAnswerer, GPT4_1_nano_Answerer

WORKFLOWS = {
    "X1": {
        "parser": DistilBERTParser(),
        "retriever": BM25Retriever(),
        "augmenter": TemplateAugmenter(),
        "answerer": GPT35Answerer(),
    },
    "X2": {
        "parser": T5XLParser(),
        "retriever": T5XLRetriever(),           # Cannot use ColBERTRetriever with T5XLParser
        "augmenter": RAGPromptAugmenter(),
        "answerer": GPT4Answerer(),
    },
    "X3": {
        "parser": DistilBERTParser(),
        "retriever": ColBERTApproxRetriever(),     # Cannot use ColBERTApproxRetriever with DistilBERTParser
        "augmenter": RAGPromptAugmenter(),
        "answerer": ClaudeAnswerer(),
    },
    "X4": {
        "parser": SBERTParser(),
        "retriever": SBERTRetriever(),
        "augmenter": RAGPromptAugmenter(),
        "answerer": ClaudeAnswerer(),
    },
    "X5": {
        "parser": ColBERTApproxParser(),
        "retriever": ColBERTApproxRetriever(),
        "augmenter": RAGPromptAugmenter(),
        "answerer": ClaudeAnswerer(),
    },
    "X6": {
        "parser": ColBERTParser(),
        "retriever": ColBERTRetriever(),
        "augmenter": ColBERTPromptAugmenter(),           # Can use another augmenter like TemplateAugmenter
        "answerer": ClaudeAnswerer(),
    },
    "X7": {
        "parser": ColBERTParser(),
        "retriever": ColBERTRetriever(),
        "augmenter": ColBERTPromptAugmenter(),
        "answerer": GPT4_1_nano_Answerer(),
    },
    "X8": {
        "parser": DistilBERTParser(),
        "retriever": ColBERTRetriever(),
        "augmenter": RAGPromptAugmenter(),
        "answerer": ClaudeAnswerer(),
    }
}