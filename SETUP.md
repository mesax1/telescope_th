# Setup

Tested with Python 3.12 and 3.13.

```
pip install -r requirements.txt
echo MCP_BEARER_TOKEN=<token> > .env
```

`src/mcp_client.py` reads `.env` from the project root. The endpoint defaults to `https://mcp-proxy.dev.telescope.vc/snowflake`; set `MCP_URL` to use another one.

## Run the pipeline

```
python run.py            # reuses cached extracts in cache/ if present
python run.py --refresh  # re-queries the warehouse (about 4 minutes)
```

`run.py` runs four steps in order:

1. `src/extract.py --plan` runs `EXPLAIN` on every query in `sql/` and writes `output/scan_report.md`, with the partitions each query reads.
2. `src/extract.py` runs the queries and caches each result in `cache/`.
3. `src/score.py` builds the market signals, applies the gates and scores the markets.
4. `src/report.py` writes the files in `output/`.

To run one extract by itself, name it: `python src/extract.py g2_reviews`.

## Outputs

| File | Contents |
|---|---|
| `output/shortlist.md` | the ranked shortlist, with the signals behind each market |
| `output/shortlist.csv` | the same shortlist as a table |
| `output/ranked_qualified_markets.csv` | all 263 qualified markets, ranked |
| `output/markets_scored.csv` | every market, with the gate it failed |
| `output/watchlist.csv` | fast-growing markets too small to rank |
| `output/scan_report.md` | partitions read by each query |

## Scan guard

`src/q.py` runs `EXPLAIN` before every query. It refuses a query that would read more than 10% of the partitions of a protected table (`COMPANY_DATA`, `COMPANY_IDENTIFIERS`, Revelio, `TRAFFIC`, `BUYERINTENT`, `FEATURE_QUESTIONS`). `SCAN_GUARD_MAX_SHARE` changes the limit.

Telescope approved one full scan of `MARTS.COMPANY_DATA` (`sql/company_data.sql`). Its result is cached in `cache/company_data.pkl`, and the pipeline never reruns it. If that file is missing, `extract.py` stops with an error. To run the scan again, pass `--allow-one-time-scan` (when the file is missing) or `--rescan-company-data` (to replace it).

## Notebook

`market_eda.ipynb` shows the exploration behind each choice in the README. It reads the same cache, so run the pipeline first. To execute it from the command line:

```
pip install jupyter
jupyter nbconvert --to notebook --execute --inplace market_eda.ipynb
```

## Backtest

`backtest.ipynb` rebuilds the signals as of five past dates (15 October 2020 to 2024) and tests them against the funding that followed. The code is in `src/backtest.py` and the queries are the `sql/backtest_*.sql` files. None of them reads a protected table. Run the pipeline first, then the notebook:

```
jupyter nbconvert --to notebook --execute --inplace backtest.ipynb
```

The first run queries the warehouse for about 45 minutes, mostly for the review extract. Later runs read `cache/`. `python src/backtest.py` prints the main results without the notebook.

## Data

`cache/` holds query results (aggregates and per-vendor extracts). Delete it after the review. Never commit `.env`.
