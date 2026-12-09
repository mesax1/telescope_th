-- Shared definitions, prepended to every query. Small G2 tables only.
-- Snapshot ends 2026-10-15. L12 = last 12 months, P12 = the 12 months before.
with cat as (
    select category_id, name as market, parentry, parentry_depth, created_at as category_created_at
    from ARCHIVE_G2.STANDARD.CATEGORY
    where parentry like '83.84.%'                 -- IT Software subtree (B2B Services is 83.696)
),
prod as (
    select p.id as product_id, p.name as product, p.vendor_id, p.main_category_id as category_id,
           p.created_at as listed_at,
           coalesce(p.survey_responses_count, 0) > 0 as reviewed
    from ARCHIVE_G2.STANDARD.PRODUCT p
    join cat c on c.category_id = p.main_category_id
    where p.type = 'Software'
),
vend as (
    select v.id as vendor_id, v.name as vendor, v.year_founded, v.employees_on_linkedin,
           v.company_website, v.ownership,
           m.cb_uuid
    from ARCHIVE_G2.STANDARD.VENDOR v
    left join (select vendor_id, any_value(crunchbase_uuid) as cb_uuid
               from ARCHIVE_G2.STANDARD.MAPPING_V1
               where crunchbase_uuid is not null group by 1) m on m.vendor_id = v.id
    where v.id in (select vendor_id from prod)
)
