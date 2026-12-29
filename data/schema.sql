CREATE TABLE IF NOT EXISTS runs(
 run_id TEXT PRIMARY KEY,pipeline TEXT,status TEXT,finished_at TEXT,error_code TEXT,
 source_rows INTEGER,accepted_rows INTEGER,rejected_rows INTEGER,target_rows INTEGER
);
INSERT OR IGNORE INTO runs VALUES
 ('R-100','orders_daily','success','2026-06-10T01:15:00Z',NULL,1000,995,5,995),
 ('R-101','customers_sync','failed','2026-06-10T02:20:00Z','SCHEMA_MISMATCH',500,0,0,0),
 ('R-102','orders_daily','success','2026-06-11T01:15:00Z',NULL,1500,1490,10,1490),
 ('R-103','billing_daily','failed','2026-06-11T02:00:00Z','RECONCILIATION_FAILED',800,795,5,790),
 ('R-104','customers_sync','success','2026-06-11T02:20:00Z',NULL,500,499,1,499),
 ('R-105','orders_daily','failed','2026-06-12T01:35:00Z','SOURCE_TIMEOUT',0,0,0,0),
 ('R-106','billing_daily','success','2026-06-12T02:00:00Z',NULL,810,808,2,808);
