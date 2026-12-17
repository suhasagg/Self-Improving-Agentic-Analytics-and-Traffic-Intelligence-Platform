"""Optional read-only model, orchestration and MCP adapters for approved aggregate reports."""
import json
from pathlib import Path
from ..core import report,recommendations
from .knowledge import graph_retrieve

def evidence(data):
    """Do not include row identities, raw request content, review text or credentials."""
    return {"window":[data["start"],data["end"]],"totals":data["totals"],
            "findings":[{"title":p["title"],"observed":p["observed"],"threshold":p["threshold"],
                         "knowledge":graph_retrieve(p["rule"])} for p in recommendations(data)]}
def summarize_gemini(client, model, data):
    """Explicit opt-in call. Never invoke automatically or treat output as a policy."""
    prompt=("Summarize the following approved aggregate analytics evidence. "
            "Distinguish observed values from suggestions. Cite document IDs. "
            "No operational changes or new facts.\n"+json.dumps(evidence(data)))
    return client.models.generate_content(model=model,contents=prompt).text

def build_adk_agent(model):
    from google.adk.agents import LlmAgent
    return LlmAgent(name="aggregate_analytics_advisor",model=model,
                    description="Explains operator-approved aggregate analytics evidence.",
                    instruction="Explain aggregate metrics and curated source IDs. Distinguish suggestions from facts. Never request raw logs or personal information. Do not perform operations.",
                    tools=[])

def build_langgraph():
    from langgraph.graph import StateGraph,START,END
    from typing import TypedDict
    class State(TypedDict,total=False):
        report:dict
        evidence:dict
        review_required:bool
    graph=StateGraph(State)
    graph.add_node("ground",lambda s:{"evidence":evidence(s["report"])})
    graph.add_node("review",lambda s:{"review_required":bool(s["evidence"]["findings"])})
    graph.add_edge(START,"ground");graph.add_edge("ground","review");graph.add_edge("review",END)
    return graph.compile()

def build_mcp(path:Path):
    from datetime import date
    from mcp.server.fastmcp import FastMCP
    server=FastMCP("Aggregate analytics")
    @server.tool()
    def get_aggregate_report(start:str,end:str,platform:str|None=None)->dict:
        """Read authorized aggregate analytics for the operator-bound database."""
        return evidence(report(path,date.fromisoformat(start),date.fromisoformat(end),platform))
    return server

if __name__=="__main__":
    import os
    path=Path(os.environ["ANALYTICS_DB"])
    if not path.is_file():raise SystemExit("database must already exist")
    build_mcp(path).run(transport="stdio")
