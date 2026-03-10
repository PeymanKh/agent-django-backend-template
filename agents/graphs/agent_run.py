from langgraph.graph import MessagesState, StateGraph

from agents.providers.llm import generate_agent_reply


def _agent_node(state: MessagesState):
    return {
        "messages": [generate_agent_reply(state["messages"])],
    }


def build_agent_run_graph(checkpointer):
    graph = StateGraph(MessagesState)
    graph.add_node("agent", _agent_node)
    graph.set_entry_point("agent")
    graph.set_finish_point("agent")
    return graph.compile(checkpointer=checkpointer)
