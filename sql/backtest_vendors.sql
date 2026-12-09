-- Backtest: vendors with a review since 2018-10-15, with founding year and the Harmonic URN that
-- links them to MARTS.FUNDING_ROUNDS (one COMPANY_FUNDING row per vendor, the best-documented one).
, av as (select distinct pr.vendor_id from ARCHIVE_G2.STANDARD.REVIEW_V5 r join prod pr on pr.product_id = r.product_id
         where r.submitted_at > '2018-10-15')
select v.vendor_id, v.vendor, v.year_founded, v.cb_uuid, f.harmonic_urn,
       f.exit_type, f.exited_at::string as exited_at
from vend v
left join TELESCOPE_PROD.MARTS.COMPANY_FUNDING f on f.cb_uuid = v.cb_uuid
where v.vendor_id in (select vendor_id from av)
qualify row_number() over (partition by v.vendor_id order by f.rounds_count desc nulls last, f.harmonic_urn) = 1
