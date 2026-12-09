-- G2-computed current-year vs prior-year page views per product (CUSTOM.G2_SCORES, 80K rows).
-- Used only as share of total: G2-wide views fell ~16x between PY and CY, so raw growth is meaningless.
select pr.category_id, pr.vendor_id, sum(s.page_views_cy) as pv_cy, sum(s.page_views_py) as pv_py
from ARCHIVE_G2.CUSTOM.G2_SCORES s
join prod pr on pr.product_id = s.product_id
group by 1, 2
