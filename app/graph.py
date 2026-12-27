"""
LangGraph wiring for one customer call.

    calling -> (confirm/reschedule) -> detail -> (urgent/unclear/unknown) -> human
            -> (wrong key) ----------------------------------------------> human
            -> (cancel / no answer) -> end

Decision agent runs once after all calls, so it is called separately
from main.py instead of being a per-call node.
"""
import os
import logging

from langgraph.graph import StateGraph, END

from .agents import (CallState, calling_agent, detail_agent, human_handoff,
                     route_after_calling, route_after_detail)

log = logging.getLogger(__name__)


def setup_langsmith() -> bool:
    """LangSmith tracing is on only if the key is present in env.
    Without a key the graph still runs normally, just untraced."""
    if os.getenv("LANGSMITH_API_KEY") or os.getenv("LANGCHAIN_API_KEY"):
        os.environ.setdefault("LANGSMITH_TRACING", "true")
        os.environ.setdefault("LANGSMITH_PROJECT", "shramii-voice-agent")
        log.info("LangSmith tracing enabled, project=%s", os.environ["LANGSMITH_PROJECT"])
        return True
    log.info("LangSmith key not set, running without tracing")
    return False


def build_graph():
    graph = StateGraph(CallState)
    graph.add_node("calling", calling_agent)
    graph.add_node("detail", detail_agent)
    graph.add_node("human", human_handoff)

    graph.set_entry_point("calling")
    graph.add_conditional_edges("calling", route_after_calling,
                                {"detail": "detail", "human": "human", "end": END})
    graph.add_conditional_edges("detail", route_after_detail,
                                {"human": "human", "end": END})
    graph.add_edge("human", END)
    return graph.compile()
