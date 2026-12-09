-- Backtest: products per market as of each date T. A product counts once it has a review before T;
-- "new" means listed on G2 from 1 January three years before T (2023 for the 2026 snapshot).
, t as (select column1::date as t from values ('2020-10-15'), ('2021-10-15'), ('2022-10-15'), ('2023-10-15'), ('2024-10-15'))
, fr as (select product_id, min(submitted_at) as first_review_at from ARCHIVE_G2.STANDARD.REVIEW_V5 group by 1)
select t.t::string as t, p.category_id,
       count_if(p.listed_at <= t.t)                                             as products,
       count_if(fr.first_review_at <= t.t)                                      as products_reviewed,
       count_if(fr.first_review_at <= t.t and p.listed_at >= date_from_parts(year(t.t) - 3, 1, 1)) as reviewed_listed_2023plus
from prod p
left join fr on fr.product_id = p.product_id
cross join t
group by 1, 2
