from openai import OpenAI
import os
from typing import Dict, Any
from graph_types import GraphState


# Setup OpenAI client with environment variables
endpoint = os.environ.get("LLM_ACCESS_ENDPOINT")
key = os.environ.get("LLM_ACCESS_KEY")
model_name_env = os.environ.get("LLM_NAME")

if not endpoint or not key or not model_name_env:
    raise ValueError(
        "Please set LLM_ACCESS_ENDPOINT, LLM_ACCESS_KEY, and LLM_NAME environment variables."
    )

# At this point we know all variables are not None
model_name = model_name_env  # We've validated it's not None above

client = OpenAI(
    api_key="Bearer " + key,
    base_url=endpoint,
)


def planner_node(state: GraphState) -> GraphState:
    print("\n[Planner] Received input:", state["input"])

    system_prompt = "You are a planner agent. Break the input task into a list of clear steps for execution. Try to keep the steps as few as possible."
    human_prompt = (
        f"Task: {state['input']}\nBreak this down into step-by-step executable actions."
    )

    response = client.chat.completions.create(
        model=model_name,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": human_prompt},
        ],
    )

    try:
        content = response.choices[0].message.content or ""
        steps = content.strip().split("\n")
        steps = [step for step in steps if step.strip()]
    except Exception as e:
        print("[Planner] Error parsing steps:", e)
        content = response.choices[0].message.content or ""
        steps = [content.strip()]

    print("[Planner] Generated Plan:")
    for i, step in enumerate(steps, 1):
        print(f"  Step {i}: {step}")

    return {
        "plan": steps,
        "step_index": 0,
        "current_step": steps[0] if steps else "",
        "input": state["input"],
        "last_output": state.get("last_output", ""),
    }
