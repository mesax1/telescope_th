-- Backtest: vendor x market review aggregates as of five past dates T (REVIEW_V5, not protected).
-- L12 = the 12 months before T, P12 = the 12 months before that, F24 = the 24 months after T (outcome only).
, t as (select column1::date as t from values ('2020-10-15'), ('2021-10-15'), ('2022-10-15'), ('2023-10-15'), ('2024-10-15'))
, rv as (
    select t.t, pr.category_id, pr.vendor_id, r.organic, r.star_rating, r.likely_to_recommend as ltr,
           r.company_segment, r.company_size,
           r.did_you_switch_from_another_software = 'Yes' as switched_in,
           case when r.submitted_at > t.t then 'F24'
                when r.submitted_at > dateadd(month, -12, t.t) then 'L12'
                else 'P12' end as win
    from ARCHIVE_G2.STANDARD.REVIEW_V5 r
    join prod pr on pr.product_id = r.product_id
    join t on r.submitted_at > dateadd(month, -24, t.t) and r.submitted_at <= dateadd(month, 24, t.t)
)
select t::string as t, category_id, vendor_id,
    count_if(win in ('L12', 'P12'))                       as reviews_24m,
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
    count_if(win <> 'F24' and company_segment = 'Enterprise')     as seg_enterprise,
    count_if(win <> 'F24' and company_segment = 'Mid-Market')     as seg_mid,
    count_if(win <> 'F24' and company_segment = 'Small Business') as seg_small,
    count_if(win <> 'F24' and company_size = 'Myself Only')       as seg_myself,
    count_if(win <> 'F24' and switched_in)                as switched_in,
    count_if(win = 'F24')                                 as fut_reviews_24,
    count_if(win = 'F24' and organic)                     as fut_organic_24
from rv
group by 1, 2, 3
