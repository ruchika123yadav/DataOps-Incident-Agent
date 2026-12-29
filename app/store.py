"""Read-only diagnostic tools over a synthetic SQLite operations snapshot."""
from pathlib import Path
import sqlite3
ROOT=Path(__file__).resolve().parents[1]
def init_db(path):
    path=Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    with sqlite3.connect(path) as db:
        db.executescript((ROOT/"data/schema.sql").read_text())
    return path

TOOLS={
 "recent_failures": "SELECT run_id,pipeline,status,finished_at,error_code FROM runs WHERE status='failed' ORDER BY finished_at DESC LIMIT 10",
 "pipeline_health": "SELECT pipeline,COUNT(*) AS runs,SUM(status='failed') AS failed,MAX(finished_at) AS last_run FROM runs GROUP BY pipeline ORDER BY pipeline",
 "reconcile_batches": "SELECT run_id,source_rows,accepted_rows,rejected_rows,target_rows FROM runs WHERE source_rows != accepted_rows+rejected_rows OR accepted_rows != target_rows",
 "lookup_run": "SELECT * FROM runs WHERE run_id=?"
}
def execute(db_file, tool, run_id=None):
    if tool not in TOOLS:
        raise ValueError("Tool not allowed")
    if tool=="lookup_run" and not run_id:
        raise ValueError("Run ID required")
    # Parameterized allowlisted queries; the agent cannot provide SQL.
    with sqlite3.connect(Path(db_file).resolve().as_uri()+"?mode=ro",uri=True) as db:
        db.row_factory=sqlite3.Row
        db.execute("PRAGMA query_only=ON")
        return [dict(row) for row in db.execute(TOOLS[tool],(run_id,) if tool=="lookup_run" else ())]
