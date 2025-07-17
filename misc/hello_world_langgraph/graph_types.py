from typing import TypedDict


class GraphState(TypedDict):
    input: str
    plan: list[str]
    step_index: int
    current_step: str
    last_output: str
