import tempfile
import unittest
import sqlite3
from pathlib import Path
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from app.agent import make_graph
from app.store import init_db,execute
from app.main import app
class ToolModel:
    def __init__(self,call):self.call=call
    def bind_tools(self,tools):return self
    def invoke(self,messages):return AIMessage(content="",tool_calls=[self.call])
class TestAgent(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory()
        self.db=init_db(Path(self.t.name)/"test.db")
    def tearDown(self):self.t.cleanup()
    def test_graph_and_tools(self):
        graph=make_graph(self.db)
        for q,tool in [("show failures","recent_failures"),("health","pipeline_health"),("reconcile counts","reconcile_batches"),("R-103","lookup_run")]:
            r=graph.invoke({"question":q,"mode":"guided"})
            self.assertEqual(r["plan"]["tool"],tool)
            self.assertEqual(r["status"],"complete")
            self.assertGreater(len(r["evidence"]),0)
    def test_no_sql_or_unknown(self):
        with self.assertRaises(ValueError):execute(self.db,"DROP TABLE runs")
        self.assertEqual(execute(self.db,"lookup_run","R-100' OR 1=1"),[])
        self.assertEqual(make_graph(self.db).invoke({"question":"Tell a joke","mode":"guided"})["status"],"clarify")
    def test_model_tool_call(self):
        model=ToolModel({"name":"lookup_run","args":{"run_id":"R-103"},"id":"test"})
        result=make_graph(self.db,model).invoke({"question":"Investigate R-103","mode":"local-llm"})
        self.assertEqual(result["evidence"][0]["error_code"],"RECONCILIATION_FAILED")
    def test_model_invalid_args(self):
        model=ToolModel({"name":"lookup_run","args":{"run_id":"DROP TABLE runs"},"id":"bad"})
        self.assertEqual(make_graph(self.db,model).invoke({"question":"Bad","mode":"local-llm"})["status"],"clarify")
    def test_api(self):
        c=TestClient(app)
        self.assertEqual(c.post("/investigate",json={"question":"recent failures"}).json()["status"],"complete")
