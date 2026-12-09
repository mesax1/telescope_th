# Where Telescope should spend its time: a ranked list of B2B SaaS markets

The ranked shortlist, with the signals behind each market, is in [output/shortlist.md](output/shortlist.md). All qualified markets are in [output/ranked_qualified_markets.csv](output/ranked_qualified_markets.csv), and every market with the gate it failed is in [output/markets_scored.csv](output/markets_scored.csv).

To install and run the code, see [SETUP.md](SETUP.md). `market_eda.ipynb` shows the exploration behind each choice below, and `backtest.ipynb` tests the ranking against history.

## How I defined and qualified a market

A market is a G2 category in the IT Software subtree, because that is where buyers compare products for the same budget. Each product counts once, in its main category, so a suite doesn't appear in thirty markets. Vendors link to `MARTS.COMPANY_FUNDING` through the Crunchbase id that G2 keeps in `MAPPING_V1`.

Of 1,690 markets with reviews in the last 24 months, 263 pass five gates:

| Gate | Rule | Markets failing |
|---|---|---|
| Software market | not a marketplace add-on or a catch-all ("Other ...") | 110 |
| Enough evidence | 8+ vendors and 200+ reviews in 24 months | 1,056 |
| Business buyers | at most 15% solo users, at least 30% mid-market or enterprise | 568 |
| Venture activity | 3+ vendors founded since 2016 with funding | 1,091 |
| Not locked | top vendor under 50% of reviews, or its NPS is 5+ points below the market or fell 5+ points | 603 |

The buyer floor is low on purpose, because early-stage B2B software often starts with smaller firms. Moving any threshold up or down keeps at least five of the six tier-1 markets.

## How the ranking works

Each signal becomes a percentile among the qualified markets. The signals average into seven weighted pillars:

| Pillar (weight) | Signals |
|---|---|
| Pull (20%) | organic review growth vs G2, without the top vendor; change in share of G2 page views; businesses researching it |
| Room (15%) | the better of fragmentation and leader dissatisfaction, averaged with how often switchers pick an early-stage challenger |
| Emerging (20%) | young vendors, new products, first rounds since 2022, few exits so far |
| Talent (15%) | young vendors' headcount growth and staff churn; share that raised recently |
| Leadership (10%) | founders from the same sector; serial or exited founders |
| Buyer (5%) | mid-market and enterprise share; few solo users |
| Exit (15%) | exits per vendor since 2016, disclosed value and multiple, IPOs; a young market is judged partly by its sector's exits |

Room takes the better of its two halves because the thesis asks for a fragmented market or a complacent incumbent. Small samples are shrunk toward the all-market value.

I set the first weights by judgement, then backtested them. I rebuilt the signals as of October 2020 to 2024 and checked which markets' young vendors raised a Series A or later in the next 24 months. Emerging and talent predicted that at every date and room predicted little, so I moved 10 points from room to those two. That improved every backtest measure. Equal weights did slightly better still, but the backtest has almost no GenAI markets. Equal weights would push most of them off the list, mainly because their buyers lean to smaller firms and they are too young for exits. A young market's exit score now leans on its sector's record instead of counting "no exits yet" as the worst case. No threshold change beat the noise between dates.

The weights are still a judgement, so I redraw them 2,000 times and order the shortlist by how often each market stays in the top 10.

Tier 1 (top 10 in 60% or more of draws) is Threat Intelligence, Answer Engine Optimization, Accounts Receivable, Security Compliance, AI Agent Builders and AI Customer Support Agents. Nine more markets make tier 2. Each entry names the incumbents, the vendors buyers leave, the challengers to call first, and the two pillars that hold it back. Markets with fewer than 40 active vendors carry a warning. `output/watchlist.csv` lists fast-growing markets that are still too small to rank.

## What I deliberately left out

I left out Revelio, because it doesn't prune on `RCID`. A filter on three ids read every partition. Buyer intent prunes only for recent months, so I read 1 September to 15 October 2026 as a level, with no trend. `TRAFFIC_V2` doesn't prune on date at all. I didn't read review text, so the reasons buyers switch are not in the model.

## What surprised, blocked or misled me

The suggested G2 join through `COMPANY_IDENTIFIERS` reads all 128 partitions for one domain, so I joined through G2's own Crunchbase ids instead. `COMPANY_DATA` prunes only for very low ids, so any vendor lookup is a full scan. Telescope approved one scan and pointed me to an id snapshot that maps the feature store's company ids. Those two sources gave headcount growth and churn.

G2 page views fall from 384M to 23M in a year, in every category at once, so I use each market's share. 68% of reviews come from review campaigns, so pull counts organic reviews only. `SWITCH_THEMES` is empty for every recent review. The MCP proxy returns about 6,000 rows per query, and my first paging had no `ORDER BY`. It silently dropped 32% of reviews until missing leader names gave it away.

## What I'd do next

1. Backtest against exits. The current backtest only measures funding within 24 months. Signals rebuilt as of 2016 to 2018 would test the exit and room pillars against later exits and their multiples.
2. Classify switch reasons inside Snowflake with Cortex, to say what incumbents get wrong.
3. Find churn for the half of young vendors that lack it.
4. Merge near-duplicate G2 categories, and add Crunchbase categories for startups not yet on G2.
