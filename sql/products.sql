-- New products appearing: G2 listings per market by listing year (products with at least one review).
select category_id,
       count(*)                                   as products,
       count_if(reviewed)                         as products_reviewed,
       count_if(reviewed and listed_at >= '2023-01-01') as reviewed_listed_2023plus,
       count_if(listed_at >= '2023-01-01')        as listed_2023plus
from prod group by 1
