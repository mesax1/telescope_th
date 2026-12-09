-- Buyer intent, 2026-09-01..2026-10-15 only. BUYERINTENT_V5 (192M rows) is clustered on VISIT_DATE
-- only for recent months; this window reads ~8% of partitions. Older months are unclustered, so no YoY.
, bi as (
    select b.visiting_organization_id as org, b.organization_employees as emp, b.visit_type,
           coalesce(b.category_id, pl.category_id) as category_id,
           pl.vendor_id
    from ARCHIVE_G2.STANDARD.BUYERINTENT_V5 b
    left join prod pl on pl.product_id = b.left_product_id
    where b.visit_date between '2026-09-01' and '2026-10-15'
)
select category_id, vendor_id,
       count(*) as visits, count(distinct org) as orgs,
       count(distinct iff(emp >= 200, org, null)) as orgs_200plus
from bi
where category_id in (select category_id from cat)
group by 1, 2
