from openai import OpenAI
import os

endpoint = os.environ.get("LLM_ACCESS_ENDPOINT")
key = os.environ.get("LLM_ACCESS_KEY")
model = os.environ.get("LLM_NAME")

if not endpoint or not key or not model:
    raise ValueError("Please set LLM_ACCESS_ENDPOINT, LLM_ACCESS_KEY, and LLM_NAME environment variables.")

client = OpenAI(
    api_key="Bearer " + key,
    base_url=endpoint,
)

chat_response = client.chat.completions.create(
    model=model,
    messages=[
        {"role": "system", "content": "You are a helpful assistant."},
        {"role": "user", "content": "Tell me a joke."},
    ]
)

print("Chat response: ", chat_response)