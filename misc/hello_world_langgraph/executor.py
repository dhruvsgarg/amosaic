from openai import OpenAI
from openai.types.chat import ChatCompletionMessageParam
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


def executor_node(state: GraphState) -> GraphState:
    step = state.get("current_step", "")
    print(f"\n[Executor] Executing step {state['step_index']+1}: {step}")

    messages: list[ChatCompletionMessageParam] = [
        {
            "role": "system",
            "content": "You are an expert assistant. Execute the task as described. You can use prior step output if it's provided.",
        },
    ]

    # Add context if this is not the first step
    if state["step_index"] > 0:
        messages.append(
            {
                "role": "user",
                "content": f"Output from previous step:\n{state['last_output']}",
            }
        )

    # Add the current step instruction
    messages.append({"role": "user", "content": f"Current step: {step}"})

    # Send to OpenAI
    response = client.chat.completions.create(
        model=model_name,
        messages=messages,
    )

    output = response.choices[0].message.content or ""
    output = output.strip()
    print(f"[Executor] Output:\n{output}")

    next_index = state["step_index"] + 1
    has_more_steps = next_index < len(state["plan"])

    updated_state: GraphState = {
        "input": state["input"],
        "plan": state["plan"],
        "step_index": next_index,
        "current_step": state["plan"][next_index] if has_more_steps else "",
        "last_output": output,
    }

    return updated_state
