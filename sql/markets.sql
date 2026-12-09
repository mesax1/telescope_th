select c.category_id, c.market, c.parentry, c.parentry_depth, c.category_created_at::string as category_created_at,
       p.name as parent_name
from cat c left join ARCHIVE_G2.STANDARD.CATEGORY p
  on p.category_id = try_to_number(split_part(c.parentry, '.', -2))
