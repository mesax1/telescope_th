-- Suite encroachment: vendors whose products are listed in 25 or more IT Software categories
-- (any listing in CATEGORY_PRODUCT, secondary categories included). For each market, how many of
-- these suite vendors are present. Small G2 tables only.
, links as (
    select distinct cp.category_id, p.vendor_id
    from ARCHIVE_G2.STANDARD.CATEGORY_PRODUCT cp
    join ARCHIVE_G2.STANDARD.PRODUCT p on p.id = cp.product_id
    join cat c on c.category_id = cp.category_id
    where p.type = 'Software'
),
suite as (
    select vendor_id, count(*) as n_categories from links group by 1 having count(*) >= 25
)
select l.category_id, count(*) as suite_vendors,
       array_to_string(array_slice(array_agg(v.name) within group (order by s.n_categories desc), 0, 4), ', ') as suite_names
from links l
join suite s on s.vendor_id = l.vendor_id
join ARCHIVE_G2.STANDARD.VENDOR v on v.id = l.vendor_id
group by 1
