from graph_builder import build_graph


def main():
    print("=== LangGraph Planner-Executor Workflow ===")

    # input_task = "Search for the top 3 tourist attractions in Paris and summarize each in two sentences."
    input_task = "Tell me about the first nobel laureate from India."

    graph = build_graph()

    initial_state = {"input": input_task}

    print("\n[Main] Starting graph execution...\n")
    final_state = graph.invoke(initial_state)

    print("\n=== Final Output ===")
    print("Last Step Output:\n", final_state.get("last_output"))


if __name__ == "__main__":
    main()
