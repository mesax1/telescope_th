"""Turn the cached extracts into market signals, qualify markets, rank them.

python src/score.py   ->  output/markets_scored.csv, output/shortlist.md
"""
import ast
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
from extract import get, ROOT  # noqa: E402

OUT = os.path.join(ROOT, "output")
YOUNG_FROM = 2016            # "early-stage era" vendor: founded 2016 or later
RECENT_ROUND = "2024-10-15"  # raised in the last 24 months of the snapshot
NEW_FUNDED_FROM = "2022-01-01"
EXCLUDED_SECTORS = {"Marketplace Apps", "B2B Marketplaces"}
# A challenger must still be early-stage: under $50M raised and no round past series B.
EARLY_STAGE_MAX_RAISED = 50e6
LATE_ROUNDS = {"series_c", "series_d", "series_e", "series_late", "private_equity", "post_ipo"}
# Shrinkage for ratios on small samples: k pseudo-observations at the all-market rate.
K_SWITCH, K_FOUNDER, K_RAISED = 10, 5, 5
K_TALENT = 5   # vendor medians of growth and churn: pseudo-vendors at the all-market median
# Exit record: a market's own record counts in proportion to its mature vendors (founded before
# YOUNG_FROM, old enough to have exited). K_EXIT pseudo-vendors carry the sector's record instead.
K_EXIT = 10
MIN_LEADER_NPS_N = 30   # leaders' NPS needs this many answers in each 12-month window

# Pillar weights, revised after the backtest (backtest.ipynb). From 2020 to 2024, emerging and talent
# predicted later Series A+ rounds at every date and room predicted little, so room moved 10 points
# to emerging and talent. Pull keeps 20%: it predicted best in 2020, right after a demand shock, and
# the GenAI markets are another one that the backtest cannot see. Exit keeps 15% because exits take
# longer than the backtest window. B2B is mostly enforced as a gate, so it weighs little.
# First version: pull 20, room 25, emerging 15, talent 10, leadership 10, b2b 5, exit 15.
WEIGHTS = {"pull": 0.20, "room": 0.15, "emerging": 0.20, "talent": 0.15,
           "leadership": 0.10, "b2b": 0.05, "exit": 0.15}


def clean(df):
    return df.replace({"": np.nan, "[]": np.nan})


def pct(s, higher_is_better=True):
    """Percentile rank among qualified markets, 0..1. Missing -> neutral 0.5."""
    r = s.rank(pct=True, ascending=higher_is_better)
    return r.fillna(0.5)


def load():
    markets = clean(get("markets"))
    markets["sector_id"] = markets.parentry.str.split(".").str[2]
    names = markets.set_index(markets.category_id.astype(str)).market
    markets["sector"] = markets.sector_id.map(names)
    markets.loc[markets.parentry_depth <= 2, "sector"] = markets.market

    v = clean(get("vendors"))
    # COMPANY_FUNDING can hold several Harmonic rows per Crunchbase uuid; keep the
    # best-documented one per vendor.
    v = (v.sort_values(["rounds_count", "total_raised_usd"], ascending=False, na_position="last")
          .drop_duplicates("vendor_id"))
    v["young"] = v.year_founded >= YOUNG_FROM
    v["funded"] = v.first_round_at.notna() | (v.total_raised_usd.fillna(0) > 0)
    v["exited"] = v.exit_type.isin(["acquired", "ipo"])
    v["early_stage"] = (v.total_raised_usd.fillna(0) < EARLY_STAGE_MAX_RAISED) & ~v.last_round_family.isin(LATE_ROUNDS)
    # Vendor-level flag. build() also drops a market's top-3 vendors from its challengers.
    v["challenger"] = v.young & ~v.exited & v.early_stage
    v["raised_recently"] = v.last_round_at >= RECENT_ROUND
    v["new_funded"] = v.first_round_at >= NEW_FUNDED_FROM
    # Headcount growth and attrition. Growth comes from the one approved COMPANY_DATA scan
    # (by Harmonic URN), else from COMPANY_FEATURE_ROWS through the external-ids snapshot.
    # Churn exists only in COMPANY_FEATURE_ROWS. Both are 1-year fractions.
    cd = clean(get("company_data"))
    cd = cd[cd.headcount_is_stale.astype(str).str.lower() != "true"]
    v = v.merge(cd[["harmonic_urn", "headcount_growth_365d"]], on="harmonic_urn", how="left")
    t = clean(get("talent"))
    v = v.merge(t[["vendor_id", "fr_growth_1y", "fr_churn_1y"]], on="vendor_id", how="left")
    v["growth_1y"] = v.headcount_growth_365d.fillna(v.fr_growth_1y)
    v["churn_1y"] = v.fr_churn_1y
    assert not v.vendor_id.duplicated().any()
    return dict(
        markets=markets, vendors=v,
        products=clean(get("products")),
        reviews=clean(get("g2_reviews")).fillna(0),
        switch=clean(get("g2_switch_out")),
        pv=clean(get("g2_pageviews")).fillna(0),
        bi_v=clean(get("buyer_intent")),
        bi_m=clean(get("buyer_intent_market")),
        exits=clean(get("exits")),
        founders=clean(get("founders")),
        suites=clean(get("suites")),
    )


def shrink(hits, n, k):
    """Ratio pulled toward the all-market rate by k pseudo-observations, so a market
    with 2 observations cannot reach 0% or 100%."""
    hits, n = hits.fillna(0), n.fillna(0)
    p0 = hits.sum() / n.sum()
    return ((hits + k * p0) / (n + k)).where(n > 0)


def shrink_median(x, by, k):
    """Median per group, pulled toward the all-group median by k pseudo-observations."""
    x = x.astype(float)
    med, n, g0 = x.groupby(by).median(), x.groupby(by).count(), x.median()
    return ((n * med + k * g0) / (n + k)).where(n > 0)


def nps(prom, det, n):
    return (100 * (prom - det) / n.where(n > 0)).astype(float)


def build(d):
    m = d["markets"].set_index("category_id")
    v = d["vendors"].set_index("vendor_id")
    r = d["reviews"].copy()
    r = r.join(v[["vendor", "young", "funded", "exited", "challenger", "raised_recently",
                  "new_funded", "employees_on_linkedin", "year_founded", "growth_1y", "churn_1y"]],
               on="vendor_id")
    r[["young", "funded", "exited", "challenger", "raised_recently", "new_funded"]] = \
        r[["young", "funded", "exited", "challenger", "raised_recently", "new_funded"]].fillna(False).astype(bool)
    r = r[r.reviews_24m > 0]
    assert not r.duplicated(["category_id", "vendor_id"]).any()
    g = r.groupby("category_id")

    f = pd.DataFrame(index=m.index)
    f["market"] = m.market
    f["sector"] = m.sector
    f["vendors_active"] = g.vendor_id.nunique()
    f["reviews_24m"] = g.reviews_24m.sum()

    # ---- Market pull ------------------------------------------------------
    org_l, org_p = g.organic_l12.sum(), g.organic_p12.sum()
    g2_org_growth = r.organic_l12.sum() / r.organic_p12.sum()
    f["organic_reviews_l12"] = org_l
    f["organic_growth_vs_g2"] = ((org_l + 10) / (org_p + 10)) / g2_org_growth
    # Breadth: the same growth without the vendor with the most organic reviews, so one
    # vendor's campaign or viral spike cannot carry a market. Pull uses this version.
    top = r.sort_values("organic_l12", ascending=False).drop_duplicates("category_id").set_index("category_id")
    f["top_vendor_organic_share_l12"] = top.organic_l12 / org_l.where(org_l > 0)
    f["organic_growth_ex_top_vs_g2"] = ((org_l - top.organic_l12 + 10) / (org_p - top.organic_p12 + 10)) / g2_org_growth
    pvv = d["pv"]
    f["pv_vendors_cy"] = pvv[pvv.pv_cy > 0].groupby("category_id").vendor_id.nunique()
    f["pv_vendors_py"] = pvv[pvv.pv_py > 0].groupby("category_id").vendor_id.nunique()
    pv = d["pv"].groupby("category_id")[["pv_cy", "pv_py"]].sum()
    share_cy = (pv.pv_cy + 50) / pv.pv_cy.sum()
    share_py = (pv.pv_py + 50) / pv.pv_py.sum()
    f["pageview_share_change"] = share_cy / share_py
    bim = d["bi_m"].set_index("category_id")
    f["intent_orgs_6wk"] = bim.orgs
    f["intent_share_200plus"] = bim.orgs_200plus / bim.orgs
    f["intent_share_under10"] = bim.orgs_under10 / bim.orgs

    # ---- Room for a new winner -------------------------------------------
    r["share24"] = r.reviews_24m / g.reviews_24m.transform("sum")
    f["hhi"] = r.assign(s2=r.share24 ** 2).groupby("category_id").s2.sum()
    f["top_vendor_share"] = g.share24.max()
    r["rank24"] = g.reviews_24m.rank(ascending=False, method="first")
    # A top-3 vendor is an incumbent in that market, whatever its age or funding.
    r["challenger"] = r.challenger & (r.rank24 > 3)
    lead = r[r.rank24 <= 3]
    lg = lead.groupby("category_id")
    f["leaders"] = lg.vendor.agg(lambda s: ", ".join(dict.fromkeys(s.dropna().astype(str))))
    f["leader_nps_l12"] = nps(lg.promoters_l12.sum(), lg.detractors_l12.sum(), lg.ltr_n_l12.sum())
    f["leader_nps_p12"] = nps(lg.promoters_p12.sum(), lg.detractors_p12.sum(), lg.ltr_n_p12.sum())
    f["market_nps_l12"] = nps(g.promoters_l12.sum(), g.detractors_l12.sum(), g.ltr_n_l12.sum())
    f["leader_nps_n_l12"], f["leader_nps_n_p12"] = lg.ltr_n_l12.sum(), lg.ltr_n_p12.sum()
    enough_l = f.leader_nps_n_l12 >= MIN_LEADER_NPS_N
    enough_both = enough_l & (f.leader_nps_n_p12 >= MIN_LEADER_NPS_N)
    f["leader_nps_change"] = (f.leader_nps_l12 - f.leader_nps_p12).where(enough_both)
    f["leader_nps_gap"] = (f.leader_nps_l12 - f.market_nps_l12).where(enough_l)

    sw = d["switch"]
    leader_keys = set(zip(lead.category_id, lead.vendor_id))
    sw_out = sw[[k in leader_keys for k in zip(sw.from_category_id, sw.from_vendor_id)]]
    f["leader_switch_out_per_100"] = 100 * sw_out.groupby("from_category_id").n.sum() / lg.reviews_24m.sum()
    # Challenger status of the winning vendor in the winning market (top-3 vendors excluded);
    # vendors with no reviews in that market fall back to the vendor-level flag.
    sw_in = sw.merge(r[["category_id", "vendor_id", "challenger"]].rename(
        columns={"category_id": "to_category_id", "vendor_id": "to_vendor_id"}), how="left",
        on=["to_category_id", "to_vendor_id"])
    sw_in["challenger"] = sw_in.challenger.fillna(sw_in.to_vendor_id.map(v.challenger)).fillna(False).astype(bool)
    sin = sw_in.groupby("to_category_id")
    f["switch_ins_24m"] = sin.n.sum()
    f["challenger_switch_wins"] = sw_in[sw_in.challenger].groupby("to_category_id").n.sum()
    f["challenger_switch_win_share"] = shrink(f.challenger_switch_wins, f.switch_ins_24m, K_SWITCH)

    ch = r[r.challenger]
    tot_l, tot_p = g.reviews_l12.sum(), g.reviews_p12.sum()
    f["challenger_share_l12"] = ch.groupby("category_id").reviews_l12.sum() / tot_l
    f["challenger_share_p12"] = ch.groupby("category_id").reviews_p12.sum() / tot_p
    f["challenger_share_gain"] = f.challenger_share_l12.fillna(0) - f.challenger_share_p12.fillna(0)

    # ---- Emerging, not saturated -----------------------------------------
    f["young_vendor_share"] = g.young.mean()
    p = d["products"].set_index("category_id")
    f["new_product_share"] = p.reviewed_listed_2023plus / p.products_reviewed
    f["new_funded_entrants"] = g.new_funded.sum()
    f["exited_vendor_share"] = g.exited.mean()
    f["category_created"] = m.category_created_at.str[:4]

    # ---- Talent: can young vendors hire and keep people -------------------
    yf = r[r.young & r.funded]
    yfg = yf.groupby("category_id")
    f["young_funded_vendors"] = yfg.vendor_id.nunique()
    f["young_funded_raised_recently"] = shrink(yfg.raised_recently.sum(), yfg.size(), K_RAISED)
    f["young_funded_with_growth"] = yfg.growth_1y.count()
    f["young_funded_headcount_growth_1y"] = shrink_median(yf.growth_1y, yf.category_id, K_TALENT)
    f["young_funded_with_churn"] = yfg.churn_1y.count()
    f["young_funded_churn_1y"] = shrink_median(yf.churn_1y, yf.category_id, K_TALENT)
    f["young_funded_median_employees"] = yfg.employees_on_linkedin.median()
    f["challengers_50plus_staff"] = r[r.challenger & (r.employees_on_linkedin >= 50)].groupby("category_id").vendor_id.nunique()

    # ---- Leadership ------------------------------------------------------
    fo = d["founders"].copy()
    fo["prior"] = fo.prior_vendor_ids.apply(lambda x: set(ast.literal_eval(x)) if isinstance(x, str) else set())
    fo["serial"] = (fo.n_founded >= 2) | (fo.n_exits.fillna(0) > 0)
    vend_markets = r.groupby("vendor_id").category_id.apply(set)
    # "Experience in the space": the founder previously worked at another G2 vendor
    # in the same sector (depth-2 G2 parent, e.g. Security, HR). Same leaf market
    # is almost never true, so it carries no signal at that level.
    cat_sector = d["markets"].set_index("category_id").sector
    vend_sectors = vend_markets.apply(lambda cs: {cat_sector.get(c) for c in cs})
    fo["prior_sectors"] = fo.prior.apply(lambda s: set().union(*[vend_sectors.get(x, set()) for x in s]) if s else set())
    yv = r[r.young][["category_id", "vendor_id"]].merge(fo, on="vendor_id")
    yv["domain_exp"] = [cat_sector.get(c) in ps for c, ps in zip(yv.category_id, yv.prior_sectors)]
    per_vendor = yv.groupby(["category_id", "vendor_id"]).agg(domain_exp=("domain_exp", "any"), serial=("serial", "any"))
    pvg = per_vendor.groupby("category_id")
    f["young_vendors_with_founder_data"] = pvg.size()
    f["founder_domain_experience_share"] = shrink(pvg.domain_exp.sum(), pvg.size(), K_FOUNDER)
    f["serial_founder_share"] = shrink(pvg.serial.sum(), pvg.size(), K_FOUNDER)

    # ---- Right kind of buyer ---------------------------------------------
    seg_all = g.reviews_24m.sum()
    f["enterprise_mid_share"] = (g.seg_enterprise.sum() + g.seg_mid.sum()) / seg_all
    f["myself_only_share"] = g.seg_myself.sum() / seg_all

    # ---- Exits -----------------------------------------------------------
    ex = d["exits"].drop_duplicates(["vendor_id", "kind"])
    # Count an exit only in the vendor's primary market (most reviews), so a
    # multi-product company's exit does not inflate every market it touches.
    primary = r.sort_values("reviews_24m", ascending=False).drop_duplicates("vendor_id")[["vendor_id", "category_id"]]
    ex = ex.merge(primary, on="vendor_id")
    ex["multiple"] = ex.value_usd / ex.raised_usd.where(ex.raised_usd > 0)
    eg = ex.groupby("category_id")
    f["exits_since_2016"] = eg.vendor_id.nunique()
    f["ipos_since_2016"] = ex[ex.kind == "ipo"].groupby("category_id").vendor_id.nunique()
    f["priced_exits"] = eg.value_usd.count()
    f["median_exit_value_usd"] = eg.value_usd.median()
    f["median_exit_multiple_on_raised"] = eg.multiple.median()
    f["exits_per_10_vendors"] = 10 * f.exits_since_2016.fillna(0) / f.vendors_active
    f["mature_vendors"] = r[r.year_founded.notna() & ~r.young].groupby("category_id").vendor_id.nunique()

    # ---- Suite encroachment (reported only; the score ignores it) ----------------------------
    su = d["suites"].set_index("category_id")
    f["suite_vendors"] = su.suite_vendors
    f["suite_names"] = su.suite_names

    count_cols = ["new_funded_entrants", "young_funded_vendors", "challengers_50plus_staff",
                  "young_funded_with_growth", "young_funded_with_churn",
                  "exits_since_2016", "ipos_since_2016", "priced_exits", "switch_ins_24m",
                  "challenger_switch_wins", "suite_vendors", "pv_vendors_cy", "pv_vendors_py", "mature_vendors"]
    f[count_cols] = f[count_cols].fillna(0)
    return f.reset_index(), r


def qualify(f):
    """Gates: what has to be true before a market is worth ranking at all."""
    gates = {
        # Catch-all buckets ("Other Marketing", "Emerging AI Software") are not markets where
        # products compete for one budget.
        "is_software_market": ~f.sector.isin(EXCLUDED_SECTORS) & f.sector.notna()
                              & ~f.market.str.match(r"(Other|Emerging) "),
        "enough_evidence": (f.vendors_active >= 8) & (f.reviews_24m >= 200),
        "business_buyers": (f.myself_only_share <= 0.15) & (f.enterprise_mid_share >= 0.30),
        "venture_activity": f.young_funded_vendors >= 3,
        # Locked-up markets pass only if the incumbent is slipping.
        # Same 5-point bar for "below the market" and "falling", so noise alone cannot let a dominated market pass.
        "not_locked": (f.top_vendor_share < 0.5) | (f.leader_nps_gap < -5) | (f.leader_nps_change < -5),
    }
    g = pd.DataFrame(gates)
    f["failed_gates"] = g.apply(lambda row: ", ".join(k for k, ok in row.items() if not ok), axis=1)
    f["qualified"] = g.all(axis=1)
    return f


def exit_shrink(s, mature, sector, k=K_EXIT):
    """Exit pillar for markets too young to have their own exit record.

    The market's own score s counts with weight mature / (mature + k). The other k pseudo-vendors
    carry the record of the other markets in its sector, weighted by their mature vendors, which is in
    turn pulled toward 0.5 (unknown) by k pseudo-vendors when the sector itself is young."""
    s, m = s.astype(float), mature.fillna(0).astype(float)
    ms = m * s
    sec_ms = ms.groupby(sector).transform("sum") - ms
    sec_m = m.groupby(sector).transform("sum") - m
    sector_score = (sec_ms + k * 0.5) / (sec_m + k)
    return (ms + k * sector_score) / (m + k)


def rank(f):
    q = f[f.qualified].copy()
    # A market with no exits has the worst exit record. Rank it below any market with a priced exit.
    # Exits with no disclosed price stay unknown (neutral 0.5 through pct()).
    none = q.exits_since_2016 == 0
    P = lambda c, hi=True: pct(q[c], hi)  # noqa: E731
    q["s_pull"] = (P("organic_growth_ex_top_vs_g2") + P("pageview_share_change") + P("intent_orgs_6wk")) / 3
    fragmentation = P("hhi", False)
    dissatisfaction = (P("leader_nps_gap", False) + P("leader_nps_change", False) + P("leader_switch_out_per_100")) / 3
    traction = (P("challenger_switch_win_share") + P("challenger_share_gain")) / 2
    # The thesis reads "fragmented OR a complacent incumbent", so take the better
    # of the two, then require evidence that newcomers are actually winning.
    q["s_room"] = 0.5 * np.maximum(fragmentation, dissatisfaction) + 0.5 * traction
    q["s_emerging"] = (P("young_vendor_share") + P("new_product_share") + P("new_funded_entrants")
                       + P("exited_vendor_share", False)) / 4
    # Talent: young vendors grow headcount, keep their staff, and can fund hiring.
    q["s_talent"] = (P("young_funded_headcount_growth_1y") + P("young_funded_churn_1y", False)
                     + P("young_funded_raised_recently")) / 3
    q["s_leadership"] = (P("founder_domain_experience_share") + P("serial_founder_share")) / 2
    q["s_b2b"] = (P("enterprise_mid_share") + P("myself_only_share", False) + P("intent_share_200plus")) / 3
    exit_value = q.median_exit_value_usd.mask(none, 0.0)
    exit_multiple = q.median_exit_multiple_on_raised.mask(none, 0.0)
    q["s_exit_own"] = (P("exits_per_10_vendors") + pct(exit_value) + pct(exit_multiple)
                       + P("ipos_since_2016")) / 4
    q["s_exit"] = exit_shrink(q.s_exit_own, q.mature_vendors, q.sector)
    q["score"] = sum(w * q[f"s_{k}"] for k, w in WEIGHTS.items())
    q = q.sort_values("score", ascending=False)
    q["rank"] = range(1, len(q) + 1)
    return q


def challengers(r, v, cats, k=3):
    """Young, unexited vendors gaining review share in each market: the Monday call list."""
    c = r[r.challenger & r.category_id.isin(cats)].copy()
    tot = r.groupby("category_id")[["reviews_l12", "reviews_p12"]].transform("sum")
    c["share_gain"] = c.reviews_l12 / tot.reviews_l12 - c.reviews_p12 / tot.reviews_p12.replace(0, np.nan)
    c = c.join(v.set_index("vendor_id")[["total_raised_usd", "last_round_family"]], on="vendor_id")
    # Organic reviews first: incentivised review campaigns can inflate the total.
    c = c.sort_values(["category_id", "organic_l12", "reviews_l12"], ascending=[True, False, False])
    return c.groupby("category_id").head(k)


if __name__ == "__main__":
    d = load()
    f, r = build(d)
    f = qualify(f)
    q = rank(f)
    os.makedirs(OUT, exist_ok=True)
    f.merge(q[["category_id", "rank", "score"] + [c for c in q if c.startswith("s_")]], on="category_id", how="left") \
     .sort_values(["rank", "reviews_24m"], ascending=[True, False]).to_csv(os.path.join(OUT, "markets_scored.csv"), index=False)
    print(f"markets: {len(f)}  with reviews: {f.vendors_active.notna().sum()}  qualified: {f.qualified.sum()}")
    print(f[f.vendors_active.notna()].failed_gates.str.split(", ").explode().value_counts().to_string())
    cols = ["rank", "market", "sector", "score"] + [f"s_{k}" for k in WEIGHTS]
    print(q[cols].head(30).round(2).to_string(index=False))
    q.to_pickle(os.path.join(ROOT, "cache", "_ranked.pkl"))
    challengers(r, d["vendors"], q.category_id.head(20)).to_pickle(os.path.join(ROOT, "cache", "_challengers.pkl"))
