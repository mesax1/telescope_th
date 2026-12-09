-- Reviews (any product, last 24 months) that name the product they switched away from.
-- Aggregated to the vendor that lost the customer and the market of the product that won it.
, sw as (
    select try_to_number(r.switch_from_product_id) as from_product_id, r.product_id as to_product_id
    from ARCHIVE_G2.STANDARD.REVIEW_V5 r
    where r.submitted_at > '2024-10-15' and r.switch_from_product_id is not null
)
select f.vendor_id as from_vendor_id, f.category_id as from_category_id,
       t.vendor_id as to_vendor_id, t.category_id as to_category_id, count(*) as n
from sw
join prod f on f.product_id = sw.from_product_id
join prod t on t.product_id = sw.to_product_id
where f.vendor_id <> t.vendor_id
group by 1, 2, 3, 4
