"""Run every extraction query through the scan guard and cache the results.

python src/extract.py            # run all (cached results are reused)
python src/extract.py --refresh  # ignore the cache
python src/extract.py --plan     # only print the scan report of each query

company_data is the one approved full scan of MARTS.COMPANY_DATA. It skips the
scan guard, is cached under a fixed name, and --refresh does not rerun it. Only
--rescan-company-data runs it again.
"""
import os, sys, time
import pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
from q import sql, scan_report, ROOT, CACHE_DIR

QUERIES = ["markets", "products", "vendors", "g2_reviews", "g2_switch_out",
           "g2_pageviews", "buyer_intent", "buyer_intent_market", "exits", "founders",
           "suites", "talent", "company_data"]
ONE_TIME_SCANS = {"company_data"}   # approved by Telescope on 2026-12-06, run once


def load_sql(name):
    base = open(os.path.join(ROOT, "sql", "_base.sql")).read()
    body = open(os.path.join(ROOT, "sql", f"{name}.sql")).read()
    return base + "\n" + body


def _one_time(name, rescan=False):
    path = os.path.join(CACHE_DIR, f"{name}.pkl")
    if os.path.exists(path) and not rescan:
        return pd.read_pickle(path)
    if not rescan and "--allow-one-time-scan" not in sys.argv:
        raise RuntimeError(f"{name} is a one-time full scan and {path} is missing. "
                           f"Run python src/extract.py {name} --allow-one-time-scan")
    df = sql(load_sql(name), cache=False, check=False)
    os.makedirs(CACHE_DIR, exist_ok=True)
    df.to_pickle(path)
    return df


def get(name, refresh=False):
    if name in ONE_TIME_SCANS:
        df = _one_time(name, rescan="--rescan-company-data" in sys.argv)
    else:
        df = sql(load_sql(name), cache=not refresh)
    df = df.copy()
    df.columns = df.columns.str.lower()
    return df


if __name__ == "__main__":
    names = [a for a in sys.argv[1:] if not a.startswith("--")] or QUERIES
    plans = []
    for n in names:
        q = load_sql(n)
        if "--plan" in sys.argv:
            rep = scan_report(q)
            rep.insert(0, "query", n)
            plans.append(rep)
            continue
        t = time.time()
        df = get(n, refresh="--refresh" in sys.argv)
        print(f"{n:15s} {len(df):>8,} rows  {time.time()-t:6.1f}s")
    if plans:
        rep = pd.concat(plans)
        rep["objects"] = rep.objects.str.replace('"', "")
        path = os.path.join(ROOT, "output", "scan_report.md")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        lines = ["# Scan report", "",
                 "Partitions each extraction query reads, from EXPLAIN on the live warehouse.",
                 "company_data is the one full scan of MARTS.COMPANY_DATA that Telescope approved; "
                 "it ran once and is read from cache/company_data.pkl.", "",
                 "| query | table | partitions read | partitions total | share |", "|---|---|---|---|---|"]
        lines += [f"| {x.query} | {x.objects} | {x.partitionsAssigned:.0f} | {x.partitionsTotal:.0f} | {x.share:.1%} |"
                  for _, x in rep.iterrows()]
        open(path, "w").write(os.linesep.join(lines) + os.linesep)
        print(open(path).read())
