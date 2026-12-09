"""Query runner with a scan guard and a local result cache.

Every query is EXPLAINed first. If the plan reads more than MAX_SHARE of the
partitions of a protected table (the large tables the brief says never to scan),
the query is refused before it runs. Results are cached under cache/ keyed by
the SQL text, so reruns of the pipeline do not hit the warehouse again.

CLI: python src/q.py "SELECT ..."   (prints the result as a table)
"""
import hashlib
import json
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
from mcp_client import MCP  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
CACHE_DIR = os.path.join(ROOT, "cache")
MAX_SHARE = float(os.environ.get("SCAN_GUARD_MAX_SHARE", "0.10"))

# Substrings of the physical object names that EXPLAIN reports for the tables
# the brief lists as too large to scan, plus the views built on COMPANY_DATA.
PROTECTED = [
    "COMPANY_DATA",            # MARTS.COMPANY_DATA, WATCHED_COMPANY_DATA, _WATCHED_COMPANY_DATA_CORE
    "COMPANY_IDENTIFIERS",     # 129M rows, does not prune on domain
    "ARCHIVE_REVELIO.",
    "STANDARD.TRAFFIC",
    "STANDARD.BUYERINTENT",
    "CUSTOM.FEATURE_QUESTIONS",
]

_m = None


class ScanGuardError(RuntimeError):
    pass


def _client():
    global _m
    _m = _m or MCP()
    return _m


def _parse(text):
    payload = json.loads(text)
    rs = payload["result_set"]
    meta = rs["resultSetMetaData"]
    return payload["query_id"], rs["data"], meta


def _raw(query: str) -> pd.DataFrame:
    """Run a query. The proxy returns only the first result partition, so larger
    results are paged out of Snowflake's stored result with RESULT_SCAN, which
    reads the cached result and does not touch the source tables again."""
    qid, data, meta = _parse(_client().call("sql_exec_tool", sql=query)[1])
    total = meta.get("numRows") or len(data)
    rows = list(data)
    if len(rows) < total:
        # LIMIT/OFFSET is only stable under a total order, so page the stored
        # result from the start, ordered by every column.
        order = ", ".join(str(i + 1) for i in range(len(meta["rowType"])))
        rows, page = [], max(len(data), 1000)
        while len(rows) < total:
            page_sql = (f"select * from table(result_scan('{qid}')) order by {order} "
                        f"limit {page} offset {len(rows)}")
            for attempt in range(3):   # the proxy sometimes drops a long response; retry the page
                try:
                    _, more, _ = _parse(_client().call("sql_exec_tool", sql=page_sql)[1])
                    break
                except Exception:
                    if attempt == 2:
                        raise
            if not more:
                raise RuntimeError(f"paging stalled at {len(rows)} of {total} rows")
            rows.extend(more)
            page = max(len(more), 1000)
    cols = [c["name"] for c in meta["rowType"]]
    df = pd.DataFrame(rows, columns=cols)
    for c in meta["rowType"]:
        if c["type"] in ("fixed", "real"):
            df[c["name"]] = pd.to_numeric(df[c["name"]], errors="coerce")
    return df


def scan_report(query: str) -> pd.DataFrame:
    """Table scans the plan would do: object, partitions total and assigned."""
    plan = _raw("explain using tabular " + query)
    scans = plan[plan.operation == "TableScan"][["objects", "partitionsTotal", "partitionsAssigned"]].copy()
    scans["share"] = scans.partitionsAssigned / scans.partitionsTotal.where(scans.partitionsTotal > 0)
    return scans


def guard(query: str) -> pd.DataFrame:
    scans = scan_report(query)
    for _, s in scans.iterrows():
        obj = str(s.objects).upper().replace('"', "")
        if any(p in obj for p in PROTECTED) and (s.share or 0) > MAX_SHARE:
            raise ScanGuardError(
                f"refused: would read {int(s.partitionsAssigned)}/{int(s.partitionsTotal)} "
                f"partitions of protected table {s.objects}")
    return scans


def sql(query: str, cache: bool = True, check: bool = True) -> pd.DataFrame:
    key = hashlib.sha1(query.encode()).hexdigest()[:16]
    path = os.path.join(CACHE_DIR, f"{key}.pkl")
    if cache and os.path.exists(path):
        return pd.read_pickle(path)
    if check:
        guard(query)
    df = _raw(query)
    if cache:
        os.makedirs(CACHE_DIR, exist_ok=True)
        df.to_pickle(path)
    return df


if __name__ == "__main__":
    pd.set_option("display.width", 250)
    pd.set_option("display.max_columns", 60)
    pd.set_option("display.max_colwidth", int(os.environ.get("COLW", 60)))
    pd.set_option("display.max_rows", 500)
    print(sql(sys.argv[1], cache=False).to_string())
