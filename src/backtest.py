"""Backtest: rebuild the market signals as of past dates and test them against what happened next.

For each date T, every input is cut to what was known at T: reviews and switches from the 24 months
before T, funding rounds and exits dated before T, products reviewed before T, markets created before T.
The signals then go through the same score.build() and score.qualify() as the live model.
The outcome is measured in the 24 months after T.

Signals with no history are left out: page views (G2_SCORES has only this year against last year),
buyer intent (older months need a scan of a protected table) and headcount growth and churn
(COMPANY_FEATURE_ROWS holds 2026 values only). Founder backgrounds are today's values.

python src/backtest.py   ->  prints the main results; backtest.ipynb shows the full analysis.
"""
import hashlib
import itertools
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
from extract import get, load_sql  # noqa: E402
from q import sql, CACHE_DIR  # noqa: E402
from score import (build, clean, exit_shrink, pct, qualify, EARLY_STAGE_MAX_RAISED, EXCLUDED_SECTORS,  # noqa: E402
                   LATE_ROUNDS, WEIGHTS)

DATES = ["2020-10-15", "2021-10-15", "2022-10-15", "2023-10-15", "2024-10-15"]
SERIES_A_PLUS = {"series_a", "series_b", "series_c", "series_d", "series_e", "series_late"}
PILLARS = ["pull", "room", "emerging", "talent", "leadership", "b2b", "exit"]
SHORTLIST_N = 12


def shift(t, months):
    return (pd.Timestamp(t) + pd.DateOffset(months=months)).strftime("%Y-%m-%d")


def per_date(name):
    """Run a dated backtest query once per date, so each date is fetched and cached on its own."""
    q = load_sql(name)
    vals = ", ".join(f"('{t}')" for t in DATES)
    assert q.count(vals) == 1, name
    if os.path.exists(os.path.join(CACHE_DIR, hashlib.sha1(q.encode()).hexdigest()[:16] + ".pkl")):
        return get(name)   # all dates already fetched in one query
    parts = []
    for t in DATES:
        df = sql(q.replace(vals, f"('{t}')"))
        df.columns = df.columns.str.lower()
        parts.append(df)
    return pd.concat(parts, ignore_index=True)


def load_bt():
    bt = {n: clean(get(f"backtest_{n}")) for n in ["products", "vendors", "rounds", "exits", "founders"]}
    bt["reviews"] = clean(per_date("backtest_reviews"))
    bt["switch"] = clean(per_date("backtest_switch"))
    bt["markets"] = clean(get("markets"))
    bt["reviews"] = bt["reviews"].fillna({c: 0 for c in bt["reviews"] if c not in ("t", "star_l12")})
    return bt


def vendors_asof(bt, t):
    """Vendor flags as the live model defines them, from rounds and exits dated before t."""
    v = bt["vendors"].drop_duplicates("vendor_id").copy()
    yr = pd.Timestamp(t).year
    ro = bt["rounds"]
    ro = ro[ro.announced_on <= t].sort_values("announced_on")
    agg = ro.groupby("vendor_id").agg(first_round_at=("announced_on", "first"),
                                      last_round_at=("announced_on", "last"),
                                      last_round_family=("round_family", "last"),
                                      total_raised_usd=("amount_usd", "sum"),
                                      rounds_count=("announced_on", "size"))
    v = v.join(agg, on="vendor_id")
    v["young"] = v.year_founded >= yr - 10                      # 2016 for the 2026 snapshot
    v["funded"] = v.first_round_at.notna()
    v["exited"] = v.exit_type.isin(["acquired", "ipo"]) & (v.exited_at <= t)
    v["early_stage"] = (v.total_raised_usd.fillna(0) < EARLY_STAGE_MAX_RAISED) & ~v.last_round_family.isin(LATE_ROUNDS)
    v["challenger"] = v.young & ~v.exited & v.early_stage
    v["raised_recently"] = v.last_round_at > shift(t, -24)
    v["new_funded"] = v.first_round_at >= f"{yr - 4}-01-01"     # 2022 for the 2026 snapshot
    v["employees_on_linkedin"] = np.nan
    v["growth_1y"] = np.nan
    v["churn_1y"] = np.nan
    return v


def inputs_asof(bt, t):
    """The dict score.build() expects, cut to date t."""
    yr = pd.Timestamp(t).year
    m = bt["markets"].copy()
    m["sector_id"] = m.parentry.str.split(".").str[2]
    names = m.set_index(m.category_id.astype(str)).market
    m["sector"] = m.sector_id.map(names)
    m.loc[m.parentry_depth <= 2, "sector"] = m.market
    m = m[m.category_created_at.fillna("1900") <= t]
    ex = bt["exits"]
    ex = ex[(ex.exit_date <= t) & (ex.exit_date >= f"{yr - 10}-01-01")]
    return dict(
        markets=m, vendors=vendors_asof(bt, t),
        products=bt["products"][bt["products"].t == t].drop(columns="t"),
        reviews=bt["reviews"][bt["reviews"].t == t].drop(columns="t"),
        switch=bt["switch"][bt["switch"].t == t].drop(columns="t"),
        pv=pd.DataFrame(columns=["category_id", "vendor_id", "pv_cy", "pv_py"], dtype=float),
        bi_m=pd.DataFrame(columns=["category_id", "orgs", "orgs_200plus", "orgs_under10"], dtype=float),
        exits=ex, founders=bt["founders"],
        suites=pd.DataFrame(columns=["category_id", "suite_vendors", "suite_names"]),
    )


def pillars(q, shrink_exit=True):
    """The live pillars, built only from the signals that have history."""
    P = lambda c, hi=True: pct(q[c], hi)  # noqa: E731
    out = pd.DataFrame(index=q.index)
    out["pull"] = P("organic_growth_ex_top_vs_g2")
    fragmentation = P("hhi", False)
    dissatisfaction = (P("leader_nps_gap", False) + P("leader_nps_change", False) + P("leader_switch_out_per_100")) / 3
    traction = (P("challenger_switch_win_share") + P("challenger_share_gain")) / 2
    out["room"] = 0.5 * np.maximum(fragmentation, dissatisfaction) + 0.5 * traction
    out["emerging"] = (P("young_vendor_share") + P("new_product_share") + P("new_funded_entrants")
                       + P("exited_vendor_share", False)) / 4
    out["talent"] = P("young_funded_raised_recently")
    out["leadership"] = (P("founder_domain_experience_share") + P("serial_founder_share")) / 2
    out["b2b"] = (P("enterprise_mid_share") + P("myself_only_share", False)) / 2
    none = q.exits_since_2016 == 0
    own = (P("exits_per_10_vendors") + pct(q.median_exit_value_usd.mask(none, 0.0))
           + pct(q.median_exit_multiple_on_raised.mask(none, 0.0)) + P("ipos_since_2016")) / 4
    out["exit"] = exit_shrink(own, q.mature_vendors, q.sector) if shrink_exit else own
    return out


def outcomes(f, r, v, bt, t):
    """What happened in each market in the 24 months after t.

    young_raises: young vendors (founded in the 10 years before t, or later) not exited at t, whose
        main market this is, that raised a Series A or later in the window.
    raises_per_10: young_raises per 10 vendors active at t.
    young_share_gain: review share of those same vendors in the window, minus their share in the
        12 months before t. New entrants count, because they are young.
    """
    yr = pd.Timestamp(t).year
    end = shift(t, 24)
    vv = v.set_index("vendor_id")
    rr = r.copy()
    rr["young_t"] = rr.vendor_id.map(vv.year_founded >= yr - 10).fillna(False).astype(bool) \
        & ~rr.vendor_id.map(vv.exited).fillna(False).astype(bool)
    # Main market: the one with the most reviews across the 24 months before and after t.
    rr["all_rev"] = rr.reviews_24m + rr.fut_reviews_24
    main = rr.sort_values("all_rev", ascending=False).drop_duplicates("vendor_id").set_index("vendor_id").category_id
    ro = bt["rounds"]
    raised = set(ro[(ro.announced_on > t) & (ro.announced_on <= end) & ro.round_family.isin(SERIES_A_PLUS)].vendor_id)
    yv = rr[rr.young_t].drop_duplicates("vendor_id").vendor_id
    hits = pd.Series([main[x] for x in yv if x in raised]).value_counts()
    o = pd.DataFrame(index=f.category_id)
    o["young_raises"] = hits.reindex(o.index).fillna(0).values
    o["raises_per_10"] = 10 * o.young_raises / f.set_index("category_id").vendors_active.reindex(o.index)
    g = rr.groupby("category_id")
    yg = rr[rr.young_t].groupby("category_id")
    share_f = yg.fut_reviews_24.sum() / g.fut_reviews_24.sum().replace(0, np.nan)
    share_l = yg.reviews_l12.sum() / g.reviews_l12.sum().replace(0, np.nan)
    o["young_share_gain"] = (share_f.reindex(o.index).fillna(0) - share_l.reindex(o.index).fillna(0)).where(
        g.fut_reviews_24.sum().reindex(o.index) > 0)
    return o


def snapshot(bt, t):
    """Signals, gates, pillars and outcomes for every market at date t."""
    d = inputs_asof(bt, t)
    f, r = build(d)
    f = qualify(f)
    o = outcomes(f, d["reviews"], d["vendors"], bt, t)
    f = f.join(o, on="category_id")
    f["t"] = t
    q = f[f.qualified].copy()
    q = q.join(pillars(q).add_prefix("s_"))
    for c in ["young_raises", "raises_per_10", "young_share_gain"]:
        q[f"pct_{c}"] = q[c].rank(pct=True)
    # The outcome is funding: how many young vendors raised a Series A or later (count), and how
    # likely one was to (rate per 10 vendors). Review share gain is kept for reference only:
    # no signal predicts it (backtest.ipynb, section 3).
    q["outcome"] = q[["pct_young_raises", "pct_raises_per_10"]].mean(axis=1)
    return f, q


def score_with(q, w):
    w = pd.Series(w).reindex(PILLARS).fillna(0)
    return q[[f"s_{p}" for p in PILLARS]].values @ (w.values / w.sum())


def spearman(a, b):
    a, b = pd.Series(a).rank(), pd.Series(b).rank()
    return a.corr(b)


def evaluate(Q, w, col="outcome"):
    """Per date: Spearman of score and outcome, and the mean outcome percentile of the top 12."""
    rows = []
    for t, q in Q.groupby("t"):
        s = score_with(q, w)
        top = q.assign(s=s).nlargest(SHORTLIST_N, "s")
        rows.append(dict(t=t, markets=len(q), spearman=spearman(s, q[col].values),
                         top12_outcome=top[col].mean()))
    return pd.DataFrame(rows)


def simplex(step=0.1, k=len(PILLARS)):
    n = int(round(1 / step))
    for cuts in itertools.combinations(range(n + k - 1), k - 1):
        parts = np.diff((-1,) + cuts + (n + k - 1,)) - 1
        yield parts / n


def blocked_folds(dates=DATES):
    """Train only on dates at least two years from the test date, so no train window overlaps the test window."""
    ts = pd.to_datetime(pd.Series(dates))
    for t in dates:
        train = [d for d, x in zip(dates, ts) if abs((x - pd.Timestamp(t)).days) >= 730]
        yield t, train


def fit_weights(Q, dates, step=0.1):
    """Weights on the simplex that maximise the mean per-date Spearman with the outcome."""
    W = np.array(list(simplex(step)))
    S = np.zeros(len(W))
    for t in dates:
        q = Q[Q.t == t]
        X = q[[f"s_{p}" for p in PILLARS]].values
        y = q.outcome.rank().values
        sc = X @ W.T
        rk = pd.DataFrame(sc).rank().values
        rk = (rk - rk.mean(0)) / rk.std(0)
        yy = (y - y.mean()) / y.std()
        S += (rk * yy[:, None]).mean(0)
    best = W[np.argmax(S)]
    return dict(zip(PILLARS, best)), S.max() / len(dates)


# Signals the backtest can rebuild, with the direction the live model rewards (+1 higher is better).
SIGNALS = {
    "organic_growth_ex_top_vs_g2": 1, "hhi": -1, "leader_nps_gap": -1, "leader_nps_change": -1,
    "leader_switch_out_per_100": 1, "challenger_switch_win_share": 1, "challenger_share_gain": 1,
    "young_vendor_share": 1, "new_product_share": 1, "new_funded_entrants": 1, "exited_vendor_share": -1,
    "young_funded_raised_recently": 1, "founder_domain_experience_share": 1, "serial_founder_share": 1,
    "enterprise_mid_share": 1, "myself_only_share": -1, "exits_per_10_vendors": 1,
    "median_exit_value_usd": 1, "median_exit_multiple_on_raised": 1, "ipos_since_2016": 1,
}


def signal_table(Q, cols, col="outcome"):
    """Spearman of each column with the outcome at each date, signed so that positive means
    the live model's direction is right."""
    rows = []
    for c, sgn in cols.items():
        rs = [sgn * spearman(q[c].values, q[col].values) for _, q in Q.groupby("t")]
        rows.append(dict(signal=c, **{t[:4]: r for t, r in zip(DATES, rs)},
                         mean=np.mean(rs), dates_positive=int(sum(r > 0 for r in rs))))
    return pd.DataFrame(rows).set_index("signal").sort_values("mean", ascending=False)


def cv_table(Q, models):
    """Out-of-sample results: weights fitted on the blocked training dates, tested on the held-out date."""
    rows, fits = [], {}
    for t, train in blocked_folds():
        fits[t] = fit_weights(Q, train)[0]
        for name, w in dict(models, fitted=fits[t]).items():
            e = evaluate(Q[Q.t == t], w).iloc[0]
            rows.append(dict(t=t[:4], model=name, spearman=e.spearman, top12_outcome=e.top12_outcome))
    return pd.DataFrame(rows), pd.DataFrame(fits).T


GATES = dict(min_vendors=8, min_reviews=200, max_myself=0.15, min_entmid=0.30, min_young_funded=3,
             max_top_share=0.5, nps_bar=5)


def qualify_with(f, g):
    """score.qualify() with every threshold as a parameter."""
    return (~f.sector.isin(EXCLUDED_SECTORS) & f.sector.notna() & ~f.market.str.match(r"(Other|Emerging) ")
            & (f.vendors_active >= g["min_vendors"]) & (f.reviews_24m >= g["min_reviews"])
            & (f.myself_only_share <= g["max_myself"]) & (f.enterprise_mid_share >= g["min_entmid"])
            & (f.young_funded_vendors >= g["min_young_funded"])
            & ((f.top_vendor_share < g["max_top_share"]) | (f.leader_nps_gap < -g["nps_bar"])
               | (f.leader_nps_change < -g["nps_bar"])))


def reference_pool(F):
    """Every software market with 5+ vendors and 100+ reviews, with the funding outcome as a
    percentile inside that fixed pool, so that results for different gates are comparable."""
    R = F[F.vendors_active.notna() & ~F.sector.isin(EXCLUDED_SECTORS) & F.sector.notna()
          & ~F.market.str.match(r"(Other|Emerging) ") & (F.vendors_active >= 5) & (F.reviews_24m >= 100)].copy()
    g = R.groupby("t")
    R["ref_outcome"] = (g.young_raises.rank(pct=True) + g.raises_per_10.rank(pct=True)) / 2
    return R


def gate_result(R, g, w):
    """Mean reference-pool outcome of the top 12 under gates g and weights w, and the mean pool size."""
    tops, sizes = [], []
    for _, f in R.groupby("t"):
        q = f[qualify_with(f, g)].copy()
        sizes.append(len(q))
        if len(q) < SHORTLIST_N:
            continue
        q = q.join(pillars(q).add_prefix("s_"))
        tops.append(q.assign(s=score_with(q, w)).nlargest(SHORTLIST_N, "s").ref_outcome.mean())
    return np.mean(tops), np.mean(sizes)


def gate_sweep(R, grid, w):
    rows = []
    for k, vals in grid.items():
        for x in vals:
            top, n = gate_result(R, dict(GATES, **{k: x}), w)
            rows.append(dict(gate=k, value=x, current=x == GATES[k], top12_outcome=top, markets=n))
    return pd.DataFrame(rows)


def run(bt=None):
    bt = bt or load_bt()
    snaps = [snapshot(bt, t) for t in DATES]
    F = pd.concat([s[0] for s in snaps], ignore_index=True)
    Q = pd.concat([s[1] for s in snaps], ignore_index=True)
    return F, Q


if __name__ == "__main__":
    F, Q = run()
    print(Q.groupby("t").size().rename("qualified").to_string())
    R, fits = cv_table(Q, {"hand": WEIGHTS, "equal": {p: 1 for p in PILLARS}})
    print(R.pivot(index="model", columns="t", values="spearman").round(3).to_string())
    print(fits.round(2).to_string())
