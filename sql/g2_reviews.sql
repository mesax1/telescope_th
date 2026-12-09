-- Vendor x market review aggregates over the last 24 months (REVIEW_V5, 3.9M rows, not a protected table).
, rv as (
    select pr.category_id, pr.vendor_id, r.product_id,
           iff(r.submitted_at > '2025-10-15', 'L12', 'P12') as win,
           r.organic, r.star_rating, r.likely_to_recommend as ltr,
           r.company_segment, r.company_size,
           r.did_you_switch_from_another_software = 'Yes' as switched_in
    from ARCHIVE_G2.STANDARD.REVIEW_V5 r
    join prod pr on pr.product_id = r.product_id
    where r.submitted_at > '2024-10-15' and r.submitted_at <= '2026-10-15'
)
select category_id, vendor_id,
    count(*)                                              as reviews_24m,
    count_if(win = 'L12')                                 as reviews_l12,
    count_if(win = 'P12')                                 as reviews_p12,
    count_if(win = 'L12' and organic)                     as organic_l12,
    count_if(win = 'P12' and organic)                     as organic_p12,
    avg(iff(win = 'L12', star_rating, null))              as star_l12,
    count_if(win = 'L12' and ltr is not null)             as ltr_n_l12,
    count_if(win = 'L12' and ltr >= 9)                    as promoters_l12,
    count_if(win = 'L12' and ltr <= 6)                    as detractors_l12,
    count_if(win = 'P12' and ltr is not null)             as ltr_n_p12,
    count_if(win = 'P12' and ltr >= 9)                    as promoters_p12,
    count_if(win = 'P12' and ltr <= 6)                    as detractors_p12,
    count_if(company_segment = 'Enterprise')              as seg_enterprise,
    count_if(company_segment = 'Mid-Market')              as seg_mid,
    count_if(company_segment = 'Small Business')          as seg_small,
    count_if(company_size = 'Myself Only')                as seg_myself,
    count_if(switched_in)                                 as switched_in
from rv
group by 1, 2
