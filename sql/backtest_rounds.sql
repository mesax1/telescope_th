-- Backtest: every equity round of those vendors, with its date (MARTS.FUNDING_ROUNDS, not protected).
, av as (select distinct pr.vendor_id from ARCHIVE_G2.STANDARD.REVIEW_V5 r join prod pr on pr.product_id = r.product_id
         where r.submitted_at > '2018-10-15')
, u as (select v.vendor_id, f.harmonic_urn
        from vend v join TELESCOPE_PROD.MARTS.COMPANY_FUNDING f on f.cb_uuid = v.cb_uuid
        where v.vendor_id in (select vendor_id from av)
        qualify row_number() over (partition by v.vendor_id order by f.rounds_count desc nulls last, f.harmonic_urn) = 1)
select u.vendor_id, fr.announced_on::string as announced_on, fr.round_family, fr.amount_usd
from u join TELESCOPE_PROD.MARTS.FUNDING_ROUNDS fr on fr.harmonic_urn = u.harmonic_urn
where fr.is_equity
