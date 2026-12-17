"""Optional LangGraph topology; aggregate findings only."""
from typing import TypedDict
from .core import recommendations

class AnalysisState(TypedDict, total=False):
    report: dict
    findings: list[dict]
    review_required: bool

def analyze(state: AnalysisState):
    return {"findings": recommendations(state["report"])}

def govern(state: AnalysisState):
    return {"review_required": bool(state["findings"])}

def build_graph():
    from langgraph.graph import StateGraph, START, END
    graph=StateGraph(AnalysisState)
    graph.add_node("aggregate_analysis",analyze)
    graph.add_node("review_gate",govern)
    graph.add_edge(START,"aggregate_analysis")
    graph.add_edge("aggregate_analysis","review_gate")
    graph.add_edge("review_gate",END)
    return graph.compile()
