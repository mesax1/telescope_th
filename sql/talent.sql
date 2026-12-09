-- Headcount growth and attrition per G2 vendor, from Telescope's feature store.
-- COMPANY_FEATURE_ROWS is keyed by an internal COMPANY_ID. The mapping to G2 and Crunchbase is in
-- SNAPSHOTS.DOMAIN__COMPANY_EXTERNAL_IDS_SNAPSHOT (711K rows, 4 partitions): the G2 vendor id first,
-- then the Crunchbase uuid, then the Harmonic URN. Only the 'etl' source tag is read, and only the
-- latest value of headcount, growth.1y and churn.1y. No protected table is touched.
, active as (
    select distinct pr.vendor_id
    from ARCHIVE_G2.STANDARD.REVIEW_V5 r join prod pr on pr.product_id = r.product_id
    where r.submitted_at > '2024-10-15'
),
ids as (
    select company_id, provider, external_id
    from TELESCOPE_PROD.SNAPSHOTS.DOMAIN__COMPANY_EXTERNAL_IDS_SNAPSHOT
    where invalidated_at is null and provider in ('g2_vendor', 'crunchbase', 'harmonic')
),
cand as (
    select vd.vendor_id, i.company_id, 1 as pri, 'g2_vendor' as via
    from vend vd join ids i on i.provider = 'g2_vendor' and i.external_id = vd.vendor_id::string
    union all
    select vd.vendor_id, i.company_id, 2, 'crunchbase'
    from vend vd join ids i on i.provider = 'crunchbase' and i.external_id = vd.cb_uuid
    union all
    select vd.vendor_id, i.company_id, 3, 'harmonic'
    from vend vd
    join TELESCOPE_PROD.MARTS.COMPANY_FUNDING f on f.cb_uuid = vd.cb_uuid
    join ids i on i.provider = 'harmonic' and i.external_id = f.harmonic_urn
),
map as (
    select vendor_id, company_id, via
    from cand
    where vendor_id in (select vendor_id from active)
    qualify row_number() over (partition by vendor_id order by pri, company_id) = 1
),
feat as (
    select company_id::string as company_id, feature_name, value::float as value, value_at
    from TELESCOPE_PROD.MARTS.COMPANY_FEATURE_ROWS
    where source_tag = 'etl' and feature_name in ('headcount', 'growth.1y', 'churn.1y')
    qualify row_number() over (partition by company_id, feature_name order by value_at desc) = 1
)
select m.vendor_id, m.via as mapped_via,
       max(iff(f.feature_name = 'headcount', f.value, null)) as fr_headcount,
       max(iff(f.feature_name = 'growth.1y', f.value, null)) as fr_growth_1y,
       max(iff(f.feature_name = 'churn.1y', f.value, null)) as fr_churn_1y,
       max(f.value_at)::string as fr_as_of
from map m
left join feat f on f.company_id = m.company_id
group by 1, 2
