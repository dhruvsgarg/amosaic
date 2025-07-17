from langgraph.graph import StateGraph, END
from typing import Dict, Any
from planner import planner_node
from executor import executor_node
from graph_types import GraphState


def should_continue(state: GraphState) -> str:
    if state["step_index"] >= len(state["plan"]):
        print("\n[Graph] All steps executed. Ending.")
        return END
    else:
        print(f"\n[Graph] Continuing to step {state['step_index'] + 1}")
        return "executor"


def build_graph():
    print("\n[GraphBuilder] Creating LangGraph...")

    graph = StateGraph(GraphState)

    graph.add_node("planner", planner_node)
    graph.add_node("executor", executor_node)

    # Entry point
    graph.set_entry_point("planner")

    # After planning, go to first execution
    graph.add_edge("planner", "executor")

    # After execution, check if more steps remain
    graph.add_conditional_edges(
        "executor",
        should_continue,
        {"executor": "executor", END: END},
    )

    final_graph = graph.compile()
    print("\n[GraphBuilder] Graph compiled successfully.")
    print(
        "[GraphBuilder] Static structure. For dynamic plans, planner output determines path."
    )
    return final_graph
