-- Backtest: switches named in reviews in the 24 months before each date T, by losing and winning vendor and market.
, t as (select column1::date as t from values ('2020-10-15'), ('2021-10-15'), ('2022-10-15'), ('2023-10-15'), ('2024-10-15'))
, sw as (
    select t.t, try_to_number(r.switch_from_product_id) as from_product_id, r.product_id as to_product_id
    from ARCHIVE_G2.STANDARD.REVIEW_V5 r
    join t on r.submitted_at > dateadd(month, -24, t.t) and r.submitted_at <= t.t
    where r.switch_from_product_id is not null
)
select sw.t::string as t, f.vendor_id as from_vendor_id, f.category_id as from_category_id,
       tp.vendor_id as to_vendor_id, tp.category_id as to_category_id, count(*) as n
from sw
join prod f on f.product_id = sw.from_product_id
join prod tp on tp.product_id = sw.to_product_id
where f.vendor_id <> tp.vendor_id
group by 1, 2, 3, 4, 5
