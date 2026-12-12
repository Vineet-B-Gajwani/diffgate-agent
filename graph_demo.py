from typing import TypedDict

from langgraph.graph import END, START, StateGraph


class State(TypedDict):
    task: str
    attempts: int
    tests_passed: bool


def implement(state: State) -> dict:
    print(f"implementing (attempt {state['attempts'] + 1})")
    return {"attempts": state["attempts"] + 1}


def test(state: State) -> dict:
    passed = state["attempts"] >= 9  # fake: tests pass on the 3rd try
    print(f"testing -> {'PASS' if passed else 'FAIL'}")
    return {"tests_passed": passed}


def route_after_test(state: State) -> str:
    if state["tests_passed"]:
        return "done"
    if state["attempts"] >= 5:
        return "give_up"
    return "retry"


graph = StateGraph(State)
graph.add_node("implement", implement)
graph.add_node("test", test)
graph.add_edge(START, "implement")
graph.add_edge("implement", "test")
graph.add_conditional_edges(
    "test",
    route_after_test,
    {"done": END, "give_up": END, "retry": "implement"},
)

app = graph.compile()

if __name__ == "__main__":
    final = app.invoke({"task": "demo", "attempts": 0, "tests_passed": False})
    print("final state:", final)