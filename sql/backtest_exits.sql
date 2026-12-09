-- Priced acquisitions and IPOs of market vendors since 2008, for the backtest (Crunchbase).
, v as (select vendor_id, cb_uuid from vend where cb_uuid is not null)
select v.vendor_id, 'acquisition' as kind,
       a."announced_on":value::string as exit_date,
       a."price":value_usd::float as value_usd,
       a."acquiree_funding_total":value_usd::float as raised_usd,
       a."acquirer_identifier":value::string as counterparty
from CRUNCHBASE_ADVANCED_FINANCIALS.PUBLIC.ACQUISITIONS a
join v on v.cb_uuid = a."acquiree_identifier":uuid::string
where try_to_date(a."announced_on":value::string) >= '2008-01-01'
union all
select v.vendor_id, 'ipo', i."went_public_on"::string,
       i."valuation":value_usd::float, null, i."stock_exchange_symbol"
from CRUNCHBASE_ADVANCED_FINANCIALS.PUBLIC.IPOS i
join v on v.cb_uuid = i."organization_identifier":uuid::string
where i."went_public_on" >= '2008-01-01'
