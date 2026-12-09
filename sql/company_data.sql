-- The one approved full scan of MARTS.COMPANY_DATA (65.8M rows, 816 partitions).
-- Telescope approved a single scan on 2026-12-06. The table is clustered on HARMONIC_ID but prunes
-- only for very low ids, so this filter still reads every partition. It returns headcount fields
-- only, for the Harmonic URNs of young funded G2 vendors (about 4,300 companies). The result is
-- cached in cache/company_data.pkl and extract.py never runs it again unless told to with
-- --rescan-company-data.
, active as (
    select distinct pr.vendor_id
    from ARCHIVE_G2.STANDARD.REVIEW_V5 r join prod pr on pr.product_id = r.product_id
    where r.submitted_at > '2024-10-15'
),
yf as (
    select distinct f.harmonic_urn
    from vend v
    join TELESCOPE_PROD.MARTS.COMPANY_FUNDING f on f.cb_uuid = v.cb_uuid
    where v.vendor_id in (select vendor_id from active)
      and v.year_founded >= 2016
      and f.harmonic_urn is not null
      and (f.first_round_at is not null or coalesce(f.total_raised_usd, 0) > 0)
)
select c.harmonic_urn, c.headcount, c.headcount_as_of::string as headcount_as_of, c.headcount_is_stale,
       c.headcount_growth_365d, c.headcount_growth_2y, c.headcount_history_points
from TELESCOPE_PROD.MARTS.COMPANY_DATA c
where c.harmonic_urn in (select harmonic_urn from yf)
