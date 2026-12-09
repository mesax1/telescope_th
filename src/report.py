"""Robustness check + the partner-facing shortlist.

python src/report.py  ->  output/shortlist.md, output/shortlist.csv
"""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
from score import K_EXIT, WEIGHTS, load, build, qualify, rank, challengers, OUT  # noqa: E402

TOP_N = 10
SMALL_MARKET = 40   # shortlist entries with fewer active vendors carry a note on thin evidence
DRAWS = 2000


def robustness(q, seed=7, weights=None):
    """Share of random weightings (Dirichlet centred on the weights) that keep each market in the top N."""
    weights = weights or WEIGHTS
    rng = np.random.default_rng(seed)
    S = q[[f"s_{k}" for k in weights]].to_numpy()
    alpha = np.array(list(weights.values())) * 20
    hits = np.zeros(len(q))
    for w in rng.dirichlet(alpha, DRAWS):
        top = np.argsort(-(S @ w))[:TOP_N]
        hits[top] += 1
    return pd.Series(hits / DRAWS, index=q.index)


def money(x):
    if pd.isna(x):
        return "n/a"
    if x >= 1e9:
        return f"${x / 1e9:.1f}B"
    return f"${x / 1e6:.0f}M" if x >= 1e6 else f"${x / 1e6:.1f}M"


def n_exits(x):
    return f"{x:.0f} exit" + ("" if x == 1 else "s")


def pc(x):
    return "n/a" if pd.isna(x) else f"{x:.0%}"


def why(row):
    out = []
    if row.organic_growth_ex_top_vs_g2 >= 1.2:
        out.append(f"organic reviews growing {row.organic_growth_ex_top_vs_g2:.1f}x the G2 average, "
                   f"without the top vendor")
    if row.pageview_share_change >= 1.5:
        out.append(f"share of G2 page views up {row.pageview_share_change:.1f}x year over year")
    if row.top_vendor_share < 0.2:
        out.append(f"fragmented (largest vendor holds {row.top_vendor_share:.0%} of reviews)")
    if row.leader_nps_gap < -5:
        out.append(f"leaders' NPS {abs(row.leader_nps_gap):.0f} pts below the market")
    if row.challenger_switch_win_share >= 0.4 and row.switch_ins_24m >= 10:
        out.append(f"{row.challenger_switch_wins:.0f} of {row.switch_ins_24m:.0f} switchers chose an "
                   f"early-stage challenger")
    if row.new_funded_entrants >= 8:
        out.append(f"{row.new_funded_entrants:.0f} vendors raised a first round since 2022")
    if row.young_funded_headcount_growth_1y >= 0.25 and row.young_funded_with_growth >= 5:
        out.append(f"young funded vendors grew headcount {row.young_funded_headcount_growth_1y:.0%} "
                   f"in a year (median of {row.young_funded_with_growth:.0f})")
    if row.young_funded_raised_recently >= 0.6:
        out.append(f"{row.young_funded_raised_recently:.0%} of young funded vendors raised in the last 24 months")
    if row.exits_since_2016 >= 3:
        price = (f"median disclosed value {money(row.median_exit_value_usd)}" if pd.notna(row.median_exit_value_usd)
                 else "no prices disclosed")
        out.append(f"{row.exits_since_2016:.0f} exits since 2016 ({price})")
    return "; ".join(out[:4])


def risk(row, n=2):
    """The pillars that hold the score back most: weight times the gap to a perfect 1.0.
    An unweighted minimum would flag the 5%-weight buyer pillar on clearly B2B markets."""
    drag = {k: (1 - row[f"s_{k}"]) * w for k, w in WEIGHTS.items()}
    priced = int(row.priced_exits) if pd.notna(row.priced_exits) else 0
    notes = {
        "pull": f"demand is below the other strong markets (organic growth {row.organic_growth_ex_top_vs_g2:.1f}x G2 "
                f"without the top vendor, page-view share {row.pageview_share_change:.1f}x)",
        "room": "leaders are entrenched and newcomers are not yet taking share",
        "emerging": "few new entrants; the market may be settling",
        "talent": f"young vendors here grow or keep staff less well than in other qualified markets "
                  f"(median headcount growth {pc(row.young_funded_headcount_growth_1y)}, "
                  f"annual staff churn {pc(row.young_funded_churn_1y)})",
        "leadership": "few founders come from the same sector or have founded before",
        "b2b": f"buyers lean to smaller firms ({row.enterprise_mid_share:.0%} of reviewers mid-market or enterprise, "
               f"{row.myself_only_share:.0%} solo users)",
        "exit": f"exit record is weaker than in other qualified markets ({n_exits(row.exits_since_2016)} since 2016, "
                f"{priced} with a disclosed price)",
    }
    if row.mature_vendors < K_EXIT:
        notes["exit"] = (f"the market is too young for its own exit record ({row.mature_vendors:.0f} vendors founded "
                         f"before 2016, {n_exits(row.exits_since_2016)}), so its exit score comes mostly from the "
                         f"{row.sector} sector")
    top = sorted(drag, key=drag.get, reverse=True)[:n]
    return "; then ".join(notes[k] for k in top)


if __name__ == "__main__":
    d = load()
    f, r = build(d)
    q = rank(qualify(f))
    q["top10_rate"] = robustness(q)
    q["tier"] = np.select([q.top10_rate >= 0.6, q.top10_rate >= 0.25], ["1: start now", "2: next"], "3: watch")
    short = q[q.top10_rate >= 0.25].sort_values(["top10_rate", "score"], ascending=False).head(15)
    ch = challengers(r, d["vendors"], short.category_id, k=4)
    vname = d["vendors"].set_index("vendor_id").vendor.str.strip()
    sw = d["switch"]

    def losing(cat):
        """Vendors in this market that lost the most customers to another product (24 months)."""
        s = sw[sw.from_category_id == cat].groupby("from_vendor_id").n.sum().nlargest(3)
        return ", ".join(f"{vname.get(k, k)} ({n} switchers lost)" for k, n in s.items()) or "no switches recorded"

    cols = ["rank", "tier", "top10_rate", "market", "sector", "score"] + [f"s_{k}" for k in WEIGHTS] + [
        "vendors_active", "reviews_24m", "organic_growth_vs_g2", "organic_growth_ex_top_vs_g2",
        "top_vendor_organic_share_l12", "pageview_share_change", "intent_orgs_6wk",
        "top_vendor_share", "hhi", "leaders", "leader_nps_gap", "leader_nps_change", "leader_switch_out_per_100",
        "switch_ins_24m", "challenger_switch_wins", "challenger_switch_win_share", "challenger_share_gain",
        "young_vendor_share", "new_product_share",
        "new_funded_entrants", "young_funded_vendors", "young_funded_raised_recently",
        "young_funded_with_growth", "young_funded_headcount_growth_1y", "young_funded_with_churn",
        "young_funded_churn_1y", "young_funded_median_employees", "founder_domain_experience_share", "serial_founder_share",
        "enterprise_mid_share", "myself_only_share", "intent_share_200plus", "exits_since_2016",
        "ipos_since_2016", "median_exit_value_usd", "median_exit_multiple_on_raised",
        "mature_vendors", "suite_vendors", "suite_names"]
    short[cols].to_csv(os.path.join(OUT, "shortlist.csv"), index=False)
    q[cols].to_csv(os.path.join(OUT, "ranked_qualified_markets.csv"), index=False)

    L = ["# Market shortlist", "",
         f"Generated from the live warehouse (G2 snapshot to 2026-10-15). {len(f.dropna(subset=['vendors_active'])):,} "
         f"G2 software markets had reviews in the last 24 months; {len(q)} passed the qualification gates. "
         f"Markets below are ordered by how often they stay in the top {TOP_N} when the pillar weights are "
         f"redrawn {DRAWS:,} times around the base weights (the `top-10 rate`), then by score.", "",
         "| # | Market | Sector | Tier | Top-10 rate | Score | Pull | Room | Emerging | Talent | Leadership | Buyer | Exit |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for i, (_, x) in enumerate(short.iterrows(), 1):
        L.append(f"| {i} | {x.market} | {x.sector} | {x.tier} | {x.top10_rate:.0%} | {x.score:.2f} | "
                 + " | ".join(f"{x[f's_{k}']:.2f}" for k in WEIGHTS) + " |")
    L += ["", "Pillar scores are percentile ranks among qualified markets (0 to 1).", ""]
    for i, (_, x) in enumerate(short.iterrows(), 1):
        c = ch[ch.category_id == x.category_id]
        names = ", ".join(f"{n.strip()} ({int(o)} organic of {int(rv)} review{'' if rv == 1 else 's'} in 12 months"
                          f"{', raised ' + money(t) if pd.notna(t) and t > 0 else ''})"
                          for n, o, rv, t in zip(c.vendor, c.organic_l12, c.reviews_l12, c.total_raised_usd)) or "none found"
        L += [f"## {i}. {x.market} ({x.sector})", "",
              f"Why: {why(x)}.", "",
              f"Main risks (largest drag on the score first): {risk(x)}.", "",
              f"Incumbents (top 3 by reviews): {x.leaders}. Challengers to call first: {names}.", "",
              f"Buyers leave: {losing(x.category_id)}. Multi-category vendors (25+ categories) also listed here: "
              f"{x.suite_vendors:.0f} ({x.suite_names if isinstance(x.suite_names, str) else 'none'}).", "",
              f"{x.vendors_active:.0f} active vendors, {x.reviews_24m:.0f} reviews in 24 months, "
              f"{x.intent_orgs_6wk:.0f} businesses researching it on G2 in the last six weeks."
              + (f" A small market (under {SMALL_MARKET} active vendors), so a few vendors move "
                 f"its signals; {x.enterprise_mid_share:.0%} of reviewers are mid-market or enterprise." if x.vendors_active < SMALL_MARKET else ""), ""]
    open(os.path.join(OUT, "shortlist.md"), "w", encoding="utf-8").write("\n".join(L))
    print("\n".join(L[:30]))
