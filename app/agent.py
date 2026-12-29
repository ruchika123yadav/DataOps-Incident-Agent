"""Bounded LangGraph agent: plan -> tool execution -> evidence-based report."""
from typing import TypedDict,Literal
import re
import os
import json
from langgraph.graph import StateGraph, START, END
from langchain_core.messages import HumanMessage,SystemMessage
from langchain_core.prompts import ChatPromptTemplate
from openai import BadRequestError
from langchain_openai import ChatOpenAI
from pydantic import BaseModel,Field,ValidationError
from .store import execute,TOOLS

class Plan(BaseModel):
    tool:Literal["recent_failures","pipeline_health","reconcile_batches","lookup_run"]
    run_id:str|None=Field(default=None,pattern=r"^R-\d{3,8}$")
class State(TypedDict,total=False):
    question:str
    mode:str
    plan:dict
    evidence:list
    trace:list
    report:str
    status:str

# Tool specifications are sent to the model; implementations are in store.py.
def tool_schema(name,description,parameters=None,required=None):
    return {"type":"function","function":{"name":name,"description":description,
            "parameters":{"type":"object","properties":parameters or {},
                          "required":required or [],"additionalProperties":False}}}
SCHEMAS=[
    tool_schema("recent_failures","Find recently failed pipeline runs."),
    tool_schema("pipeline_health","Summarize status and last run for each pipeline."),
    tool_schema("reconcile_batches","Find batches with reconciliation mismatches."),
    tool_schema("lookup_run","Look up a particular run ID such as R-103.",
                {"run_id":{"type":"string","description":"Run identifier e.g. R-103"}},["run_id"])
]

def guided_plan(q):
    q=q.lower()
    m=re.search(r"\br-\d{3,8}\b",q)
    if m:
        return Plan(tool="lookup_run",run_id=m.group().upper())
    if any(w in q for w in ["reconcil","mismatch","counts","row count"]):
        return Plan(tool="reconcile_batches")
    if any(w in q for w in ["failed","failure","incident","error"]):
        return Plan(tool="recent_failures")
    if any(w in q for w in ["health","status","pipeline","summary"]):
        return Plan(tool="pipeline_health")
    return None

def make_graph(db,model=None):
    def plan(state):
        try:
            if state["mode"]=="guided":
                selected=guided_plan(state["question"])
            else:
                llm=model or ChatOpenAI(model=os.getenv("LOCAL_MODEL","qwen2.5:7b"),
                    base_url=os.getenv("LOCAL_LLM_URL","http://localhost:11434/v1"),api_key="local-only",
                    temperature=0,timeout=90,max_tokens=250,max_retries=0)
                try:
                    response=llm.bind_tools(SCHEMAS).invoke([
                        SystemMessage(content="Choose exactly one read-only diagnostic tool for the question. Never request arbitrary SQL. If unrelated, don't call a tool."),
                        HumanMessage(content=state["question"])])
                    calls=response.tool_calls
                except BadRequestError:
                    calls=[]
                selected=Plan(tool=calls[0]["name"],**calls[0]["args"]) if len(calls)==1 else None
                # Free local engines vary in native tool support. JSON planning is
                # still model-driven and checked against the same tool allowlist.
                if not calls:
                    prompt=ChatPromptTemplate.from_messages([
                        ("system","Return JSON with tool and run_id. Choose one tool: recent_failures (failed jobs), pipeline_health (status summary), reconcile_batches (row counts), lookup_run (particular run ID). For lookup_run copy the exact R-number from the question. For all other tools use null run_id. For unrelated queries use null tool and null run_id. Never supply SQL."),
                        ("human","{question}")])
                    selected=(prompt|llm.with_structured_output(Plan,method="json_mode")).invoke({"question":state["question"]})
            if not selected or selected.tool=="lookup_run" and not selected.run_id:
                return {"status":"clarify","trace":["No valid tool selected"],"report":"Ask about pipeline health, recent failures, reconciliation, or a run ID.","plan":{}}
            return {"plan":selected.model_dump(),"trace":[f"Selected {selected.tool}"],"status":"planned"}
        except (ValidationError,ValueError,KeyError,TypeError):
            return {"status":"clarify","trace":["Rejected invalid tool arguments"],"report":"Could not validate the requested tool.","plan":{}}
    def run_tool(state):
        p=Plan.model_validate(state["plan"])
        records=execute(db,p.tool,p.run_id)
        return {"evidence":records,"trace":state["trace"]+[f"Executed allowlisted read-only query; {len(records)} rows"],"status":"retrieved"}
    def report(state):
        rows=state["evidence"]; name=state["plan"]["tool"]
        if not rows:
            summary="No matching records in the snapshot."
        elif name=="recent_failures":
            summary=f"{len(rows)} failed runs. Latest: {rows[0]['run_id']} · {rows[0]['pipeline']} · {rows[0]['error_code']}."
        elif name=="reconcile_batches":
            summary=f"{len(rows)} run(s) have reconciliation mismatches. Review accepted, rejected and target counts before replay."
        elif name=="lookup_run":
            r=rows[0]; summary=f"{r['run_id']} is {r['status']} ({r['pipeline']}). Error: {r['error_code'] or 'none'}."
        else:
            summary=f"Reviewed {len(rows)} pipelines. Total failed runs: {sum(r['failed'] for r in rows)}."
        return {"report":summary,"trace":state["trace"]+["Prepared report directly from tool evidence"],"status":"complete"}
    graph=StateGraph(State)
    graph.add_node("plan",plan); graph.add_node("execute",run_tool); graph.add_node("report",report)
    graph.add_edge(START,"plan")
    graph.add_conditional_edges("plan",lambda s:"execute" if s["status"]=="planned" else "stop",{"execute":"execute","stop":END})
    graph.add_edge("execute","report"); graph.add_edge("report",END)
    return graph.compile()
