# Scan report

Partitions each extraction query reads, from EXPLAIN on the live warehouse.
company_data is the one full scan of MARTS.COMPANY_DATA that Telescope approved; it ran once and is read from cache/company_data.pkl.

| query | table | partitions read | partitions total | share |
|---|---|---|---|---|
| markets | ARCHIVE_G2.STANDARD.CATEGORY | 1 | 1 | 100.0% |
| markets | ARCHIVE_G2.STANDARD.CATEGORY | 1 | 1 | 100.0% |
| products | ARCHIVE_G2.STANDARD.CATEGORY | 1 | 1 | 100.0% |
| products | ARCHIVE_G2.STANDARD.PRODUCT | 24 | 24 | 100.0% |
| vendors | ARCHIVE_G2.STANDARD.CATEGORY | 1 | 1 | 100.0% |
| vendors | ARCHIVE_G2.STANDARD.PRODUCT | 24 | 24 | 100.0% |
| vendors | ARCHIVE_G2.STANDARD.VENDOR | 15 | 15 | 100.0% |
| vendors | ARCHIVE_G2.STANDARD.REVIEW_V5 | 112 | 112 | 100.0% |
| vendors | ARCHIVE_G2.STANDARD.MAPPING_V1 | 8 | 8 | 100.0% |
| vendors | TELESCOPE_PROD.sqlmesh__MARTS.MARTS__COMPANY_FUNDING__3266378708 | 16 | 16 | 100.0% |
| g2_reviews | ARCHIVE_G2.STANDARD.CATEGORY | 1 | 1 | 100.0% |
| g2_reviews | ARCHIVE_G2.STANDARD.PRODUCT | 24 | 24 | 100.0% |
| g2_reviews | ARCHIVE_G2.STANDARD.REVIEW_V5 | 112 | 112 | 100.0% |
| g2_switch_out | ARCHIVE_G2.STANDARD.CATEGORY | 1 | 1 | 100.0% |
| g2_switch_out | ARCHIVE_G2.STANDARD.PRODUCT | 24 | 24 | 100.0% |
| g2_switch_out | ARCHIVE_G2.STANDARD.REVIEW_V5 | 112 | 112 | 100.0% |
| g2_pageviews | ARCHIVE_G2.STANDARD.CATEGORY | 1 | 1 | 100.0% |
| g2_pageviews | ARCHIVE_G2.STANDARD.PRODUCT | 24 | 24 | 100.0% |
| g2_pageviews | ARCHIVE_G2.CUSTOM.G2_SCORES | 8 | 8 | 100.0% |
| buyer_intent | ARCHIVE_G2.STANDARD.CATEGORY | 1 | 1 | 100.0% |
| buyer_intent | ARCHIVE_G2.STANDARD.PRODUCT | 24 | 24 | 100.0% |
| buyer_intent | ARCHIVE_G2.STANDARD.BUYERINTENT_V5 | 32 | 637 | 5.0% |
| buyer_intent_market | ARCHIVE_G2.STANDARD.CATEGORY | 1 | 1 | 100.0% |
| buyer_intent_market | ARCHIVE_G2.STANDARD.PRODUCT | 24 | 24 | 100.0% |
| buyer_intent_market | ARCHIVE_G2.STANDARD.BUYERINTENT_V5 | 32 | 637 | 5.0% |
| exits | ARCHIVE_G2.STANDARD.CATEGORY | 1 | 1 | 100.0% |
| exits | ARCHIVE_G2.STANDARD.PRODUCT | 24 | 24 | 100.0% |
| exits | ARCHIVE_G2.STANDARD.VENDOR | 15 | 15 | 100.0% |
| exits | ARCHIVE_G2.STANDARD.MAPPING_V1 | 8 | 8 | 100.0% |
| founders | ARCHIVE_G2.STANDARD.CATEGORY | 1 | 1 | 100.0% |
| founders | ARCHIVE_G2.STANDARD.PRODUCT | 24 | 24 | 100.0% |
| founders | ARCHIVE_G2.STANDARD.VENDOR | 15 | 15 | 100.0% |
| founders | ARCHIVE_G2.STANDARD.MAPPING_V1 | 8 | 8 | 100.0% |
| suites | ARCHIVE_G2.STANDARD.CATEGORY | 1 | 1 | 100.0% |
| suites | ARCHIVE_G2.STANDARD.CATEGORY_PRODUCT | 3 | 3 | 100.0% |
| suites | ARCHIVE_G2.STANDARD.PRODUCT | 24 | 24 | 100.0% |
| suites | ARCHIVE_G2.STANDARD.VENDOR | 15 | 15 | 100.0% |
| talent | ARCHIVE_G2.STANDARD.CATEGORY | 1 | 1 | 100.0% |
| talent | ARCHIVE_G2.STANDARD.PRODUCT | 24 | 24 | 100.0% |
| talent | ARCHIVE_G2.STANDARD.REVIEW_V5 | 112 | 112 | 100.0% |
| talent | ARCHIVE_G2.STANDARD.VENDOR | 15 | 15 | 100.0% |
| talent | ARCHIVE_G2.STANDARD.MAPPING_V1 | 8 | 8 | 100.0% |
| talent | TELESCOPE_PROD.sqlmesh__SNAPSHOTS.SNAPSHOTS__DOMAIN__COMPANY_EXTERNAL_IDS_SNAPSHOT__3281704871 | 4 | 4 | 100.0% |
| talent | TELESCOPE_PROD.sqlmesh__MARTS.MARTS__COMPANY_FUNDING__3266378708 | 16 | 16 | 100.0% |
| talent | TELESCOPE_PROD.sqlmesh__FEATURES.FEATURES__FEAT_COMPANY__HEADCOUNT__40208264 | 51 | 51 | 100.0% |
| talent | TELESCOPE_PROD.sqlmesh__FEATURES.FEATURES__FEAT_COMPANY__GROWTH_WINDOWS__1582898121 | 165 | 166 | 99.4% |
| talent | TELESCOPE_PROD.sqlmesh__FEATURES.FEATURES__FEAT_COMPANY__GROWTH_BY_DEPT__3182945634 | 6 | 14 | 42.9% |
| company_data | ARCHIVE_G2.STANDARD.CATEGORY | 1 | 1 | 100.0% |
| company_data | ARCHIVE_G2.STANDARD.PRODUCT | 24 | 24 | 100.0% |
| company_data | ARCHIVE_G2.STANDARD.VENDOR | 15 | 15 | 100.0% |
| company_data | ARCHIVE_G2.STANDARD.MAPPING_V1 | 8 | 8 | 100.0% |
| company_data | ARCHIVE_G2.STANDARD.REVIEW_V5 | 112 | 112 | 100.0% |
| company_data | TELESCOPE_PROD.sqlmesh__MARTS.MARTS__COMPANY_FUNDING__3266378708 | 16 | 16 | 100.0% |
| company_data | TELESCOPE_PROD.sqlmesh__MARTS.MARTS__COMPANY_DATA__469911489 | 829 | 829 | 100.0% |
