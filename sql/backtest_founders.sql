-- Founders of vendors founded 2010 or later, for the backtest: have they founded before, and do they come from the market.
-- Crunchbase ORGANIZATIONS (7.3M), PEOPLE (2.2M), JOBS (3.5M): none is a protected table.
, yv as (select vendor_id, cb_uuid from vend where cb_uuid is not null and year_founded >= 2010),
fo as (
    select yv.vendor_id, f.value:uuid::string as person_uuid
    from yv
    join CRUNCHBASE_ADVANCED_FINANCIALS.PUBLIC.ORGANIZATIONS o on o.UUID = yv.cb_uuid,
    lateral flatten(input => o."founder_identifiers") f
),
pj as (   -- each founder's jobs at other orgs that are also G2 vendors in our markets
    select fo.vendor_id, fo.person_uuid, v2.vendor_id as prior_vendor_id
    from fo
    join CRUNCHBASE_ADVANCED_FINANCIALS.PUBLIC.JOBS j on j."person_identifier":uuid::string = fo.person_uuid
    join vend v2 on v2.cb_uuid = j."organization_identifier":uuid::string
    where v2.vendor_id <> fo.vendor_id
)
select fo.vendor_id, fo.person_uuid,
       any_value(p."num_founded_organizations") as n_founded, any_value(p."num_exits") as n_exits,
       array_agg(distinct pj.prior_vendor_id) as prior_vendor_ids
from fo
left join CRUNCHBASE_ADVANCED_FINANCIALS.PUBLIC.PEOPLE p on p.UUID = fo.person_uuid
left join pj on pj.person_uuid = fo.person_uuid and pj.vendor_id = fo.vendor_id
group by 1, 2
