-- Vendor attributes: G2 firmographics + reconciled funding and exits from MARTS.COMPANY_FUNDING
-- (3M rows, 16 partitions), linked through the Crunchbase uuid that G2 itself maintains.
select v.vendor_id, v.vendor, v.year_founded, v.employees_on_linkedin, v.ownership, v.cb_uuid,
       f.harmonic_urn, f.total_raised_usd, f.first_round_at::string as first_round_at, f.first_round_family,
       f.last_round_at::string as last_round_at,
       f.last_round_family, f.last_round_amount_usd, f.rounds_count, f.funding_stage,
       f.last_valuation_usd, f.exit_type, f.exited_at::string as exited_at
from vend v
left join TELESCOPE_PROD.MARTS.COMPANY_FUNDING f on f.cb_uuid = v.cb_uuid
where v.vendor_id in (   -- vendors with at least one review in the 24-month window
    select pr.vendor_id from ARCHIVE_G2.STANDARD.REVIEW_V5 r join prod pr on pr.product_id = r.product_id
    where r.submitted_at > '2024-10-15')
