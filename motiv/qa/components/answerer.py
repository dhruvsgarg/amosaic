import os
from openai import OpenAI

class Answerer:
    def __init__(self):
        endpoint = os.environ.get("LLM_ACCESS_ENDPOINT")
        key = os.environ.get("LLM_ACCESS_KEY")
        model = os.environ.get("LLM_NAME")

        if not endpoint or not key or not model:
            raise ValueError("Please set LLM_ACCESS_ENDPOINT, LLM_ACCESS_KEY, and LLM_NAME environment variables.")

        self.client = OpenAI(
            api_key="Bearer " + key,
            base_url=endpoint,
        )
        self.model = model

    def answer(self, prompt: str) -> str:
        raise NotImplementedError

class GPT35Answerer(Answerer):
    def answer(self, prompt):
        chat_response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": "You are a helpful assistant."},
                {"role": "user", "content": prompt},
            ]
        )
        return chat_response.choices[0].message.content or "No response from " + self.model

class GPT4Answerer(Answerer):
    def answer(self, prompt):
        chat_response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": "You are a highly intelligent assistant."},
                {"role": "user", "content": prompt},
            ]
        )
        return chat_response.choices[0].message.content or "No response from " + self.model

class ClaudeAnswerer(Answerer):
    def answer(self, prompt):
        chat_response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": "You are a highly intelligent assistant."},
                {"role": "user", "content": prompt},
            ]
        )
        return chat_response.choices[0].message.content or "No response from " + self.model

class GPT4_1_nano_Answerer(Answerer):
    def answer(self, prompt):
        chat_response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": "You are a highly intelligent assistant."},
                {"role": "user", "content": prompt},
            ]
        )
        return chat_response.choices[0].message.content or "No response from " + self.model

class FallThroughAnswerer(Answerer):
    def answer(self, prompt):
        return prompt