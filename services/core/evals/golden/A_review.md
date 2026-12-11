# Family A golden answers (generated; read these before rating)

| case | question | dataset | filters | args | golden headline |
|---|---|---|---|---|---|
| A-001 | tree | one_supplier | {} | {} | 23 rows, first {'code': '50', 'name': 'Logistics & Transportation', 'level': 1, 'parent_code': None, 'amount': 243840.0, 'lines': 10, 'suppliers': 1, 'share': 0.816367} |
| A-002 | tree | many | {"date_from": "2025-03-21", "date_to": "2025-10-19", "business_unit": "Plant 1", "category": "50"} | {} | 3 rows, first {'code': '50', 'name': 'Logistics & Transportation', 'level': 1, 'parent_code': None, 'amount': 18770.4, 'lines': 3, 'suppliers': 3, 'share': 1.0} |
| A-003 | tree | ties | {"date_from": "2025-01-10", "date_to": "2025-03-12", "business_unit": "(none)", "category": "10.10"} | {} | 0 rows |
| A-004 | tree | dominant | {"date_from": "2025-08-06", "business_unit": "Lab \"North\"; 5% é", "category": "50.20.10"} | {} | 3 rows, first {'code': '50', 'name': 'Logistics & Transportation', 'level': 1, 'parent_code': None, 'amount': 35006.4, 'lines': 1, 'suppliers': 1, 'share': 1.0} |
| A-005 | tree | long_tail | {"date_to": "2025-05-14", "business_unit": "Lab \"North\"; 5% é", "category": "UNCLASSIFIED"} | {} | 0 rows |
| A-006 | tree | unclassified | {"date_from": "2025-07-28", "date_to": "2025-07-28", "business_unit": "Lab \"North\"; 5% é"} | {} | 0 rows |
| A-007 | tree | multi_currency | {"date_from": "2025-02-01", "date_to": "2025-02-01", "category": "10"} | {} | 3 rows, first {'code': '10', 'name': 'Raw Materials', 'level': 1, 'parent_code': None, 'amount': 2712.53, 'lines': 1, 'suppliers': 1, 'share': 1.0} |
| A-008 | tree | credit_notes | {"date_from": "2025-06-26", "date_to": "2025-06-26", "business_unit": "Plant 1", "category": "50.20"} | {} | 3 rows, first {'code': '50', 'name': 'Logistics & Transportation', 'level': 1, 'parent_code': None, 'amount': 7200.0, 'lines': 1, 'suppliers': 1, 'share': 1.0} |
| A-009 | tree | zero_qty | {"business_unit": "(none)", "category": "50"} | {} | 3 rows, first {'code': '50', 'name': 'Logistics & Transportation', 'level': 1, 'parent_code': None, 'amount': 27465.6, 'lines': 2, 'suppliers': 2, 'share': 1.0} |
| A-010 | tree | no_dates | {"date_from": "2025-06-12", "date_to": "2025-10-06", "business_unit": "(none)", "category": "10.10.10"} | {} | 3 rows, first {'code': '10', 'name': 'Raw Materials', 'level': 1, 'parent_code': None, 'amount': 79.52, 'lines': 1, 'suppliers': 1, 'share': 1.0} |
| A-011 | tree | one_month | {"date_from": "2025-05-01", "date_to": "2025-05-28", "business_unit": "Lab \"North\"; 5% é", "category": "40"} | {} | 5 rows, first {'code': '40', 'name': 'Maintenance, Repair & Operations', 'level': 1, 'parent_code': None, 'amount': 27021.42, 'lines': 5, 'suppliers': 5, 'share': 1.0} |
| A-012 | tree | two_years | {"date_from": "2025-01-08", "category": "UNCLASSIFIED"} | {} | 1 rows, first {'code': 'UNCLASSIFIED', 'name': '(unclassified)', 'level': 1, 'parent_code': None, 'amount': 29181.71, 'lines': 3, 'suppliers': 2, 'share': 1.0} |
| A-013 | tree | empty | {"date_to": "2025-06-15", "category": "10.10"} | {} | 0 rows |
| A-014 | top | one_supplier | {"date_from": "2025-09-03", "date_to": "2025-09-03", "business_unit": "(none)", "category": "UNCLASSIFIED"} | {"limit": null} | 0 rows |
| A-015 | top | many | {"business_unit": "Lab \"North\"; 5% é", "category": "50.20"} | {"limit": 50} | 3 rows, first {'supplier_name': 'Delta Tools', 'amount': 55372.8, 'lines': 2, 'categories': 1, 'share': 0.543997} |
| A-016 | top | ties | {"date_from": "2025-01-10", "date_to": "2025-03-12", "category": "10.10.10"} | {"limit": 1} | 1 rows, first {'supplier_name': 'Tie A', 'amount': 1000.0, 'lines': 1, 'categories': 1, 'share': 0.235294} |
| A-017 | top | dominant | {"date_from": "2025-01-01", "date_to": "2025-12-20", "business_unit": "Lab \"North\"; 5% é"} | {"limit": null} | 4 rows, first {'supplier_name': 'Giant Corp', 'amount': 39347.95, 'lines': 12, 'categories': 6, 'share': 0.979437} |
| A-018 | top | long_tail | {"date_from": "2025-05-14", "business_unit": "HQ", "category": "50"} | {"limit": 50} | 1 rows, first {'supplier_name': 'Gamma Mega', 'amount': 10320.0, 'lines': 1, 'categories': 1, 'share': 1.0} |
| A-019 | top | unclassified | {"date_to": "2025-08-08", "business_unit": "Lab \"North\"; 5% é", "category": "10.10.10"} | {"limit": 1} | 0 rows |
| A-020 | top | multi_currency | {"date_from": "2025-07-05", "business_unit": "(none)"} | {"limit": null} | 2 rows, first {'supplier_name': 'Acme Fasteners', 'amount': 1489.63, 'lines': 3, 'categories': 3, 'share': 0.965606} |
| A-021 | top | credit_notes | {"date_to": "2025-07-14", "business_unit": "(none)"} | {"limit": 50} | 2 rows, first {'supplier_name': 'Acme Fasteners', 'amount': 32640.35, 'lines': 2, 'categories': 2, 'share': 0.988877} |
| A-022 | top | zero_qty | {"date_from": "2025-07-11", "date_to": "2025-07-11", "business_unit": "Lab \"North\"; 5% é", "category": "50.20.10"} | {"limit": 1} | 1 rows, first {'supplier_name': 'Evergreen Oils', 'amount': 31200.0, 'lines': 1, 'categories': 1, 'share': 1.0} |
| A-023 | top | no_dates | {"date_from": "2025-02-01", "date_to": "2025-02-01", "business_unit": "Lab \"North\"; 5% é", "category": "30"} | {"limit": null} | 1 rows, first {'supplier_name': 'Acme Fasteners', 'amount': 133.08, 'lines': 1, 'categories': 1, 'share': 1.0} |
| A-024 | top | one_month | {"date_from": "2025-05-06", "date_to": "2025-05-06", "category": "40.10"} | {"limit": 50} | 1 rows, first {'supplier_name': 'Café Müller GmbH', 'amount': 8990.0, 'lines': 1, 'categories': 1, 'share': 1.0} |
| A-025 | top | two_years | {"business_unit": "Plant 1", "category": "50.20.10"} | {"limit": 1} | 1 rows, first {'supplier_name': 'Delta Tools', 'amount': 124523.6, 'lines': 3, 'categories': 1, 'share': 0.63424} |
| A-026 | top | empty | {"date_from": "2025-06-15", "date_to": "2025-06-15", "business_unit": "Lab \"North\"; 5% é", "category": "UNCLASSIFIED"} | {"limit": null} | 0 rows |
| A-027 | count | one_supplier | {"date_from": "2025-01-19", "date_to": "2025-12-06", "business_unit": "Lab \"North\"; 5% é", "category": "50.20.10"} | {"level": 3} | 1 rows, first {'code': '50.20.10', 'name': 'Warehousing', 'suppliers': 1, 'amount': 10560.0, 'top_supplier_share': 1.0} |
| A-028 | count | many | {"date_from": "2025-07-13", "business_unit": "(none)"} | {"level": 1} | 5 rows, first {'code': '10', 'name': 'Raw Materials', 'suppliers': 2, 'amount': 1541.5, 'top_supplier_share': 0.704833} |
| A-029 | count | ties | {"date_to": "2025-02-11", "business_unit": "Plant 1", "category": "10"} | {"level": 2} | 1 rows, first {'code': '10.10', 'name': 'Metals', 'suppliers': 5, 'amount': 4250.0, 'top_supplier_share': 0.235294} |
| A-030 | count | dominant | {"date_from": "2025-09-22", "date_to": "2025-09-22", "category": "50.20"} | {"level": 3} | 1 rows, first {'code': '50.20.10', 'name': 'Warehousing', 'suppliers': 1, 'amount': 35006.4, 'top_supplier_share': 1.0} |
| A-031 | count | long_tail | {"category": "UNCLASSIFIED"} | {"level": 1} | 1 rows, first {'code': 'UNCLASSIFIED', 'name': '(unclassified)', 'suppliers': 2, 'amount': 867.99, 'top_supplier_share': 0.993099} |
| A-032 | count | unclassified | {"date_from": "2025-04-22", "date_to": "2025-10-22", "business_unit": "(none)", "category": "10.10"} | {"level": 2} | 0 rows |
| A-033 | count | multi_currency | {"business_unit": "Lab \"North\"; 5% é", "category": "UNCLASSIFIED"} | {"level": 3} | 0 rows |
| A-034 | count | credit_notes | {"date_from": "2025-04-14", "date_to": "2025-10-04", "business_unit": "Lab \"North\"; 5% é"} | {"level": 1} | 4 rows, first {'code': '60', 'name': 'Energy & Utilities', 'suppliers': 2, 'amount': 2063.62, 'top_supplier_share': 0.558291} |
| A-035 | count | zero_qty | {"date_from": "2025-01-02", "date_to": "2025-12-24", "category": "UNCLASSIFIED"} | {"level": 2} | 1 rows, first {'code': 'UNCLASSIFIED', 'name': '(unclassified)', 'suppliers': 1, 'amount': 2396.83, 'top_supplier_share': 1.0} |
| A-036 | count | no_dates | {"date_from": "2025-07-20", "category": "50.20"} | {"level": 3} | 1 rows, first {'code': '50.20.10', 'name': 'Warehousing', 'suppliers': 2, 'amount': 25257.6, 'top_supplier_share': 0.940707} |
| A-037 | count | one_month | {"date_to": "2025-05-14", "business_unit": "Plant 1", "category": "UNCLASSIFIED"} | {"level": 1} | 0 rows |
| A-038 | count | two_years | {"date_from": "2024-04-16", "date_to": "2024-04-16", "business_unit": "(none)", "category": "10.10"} | {"level": 2} | 0 rows |
| A-039 | count | empty | {"date_from": "2025-06-15", "date_to": "2025-06-15", "business_unit": "(none)", "category": "10.10.10"} | {"level": 3} | 0 rows |
| A-040 | trend | one_supplier | {"date_from": "2025-02-16", "date_to": "2025-09-12", "business_unit": "Plant 2", "category": "50"} | {"item_key": "no such item"} | 0 rows |
| A-041 | trend | many | {"date_from": "2025-01-08", "date_to": "2025-12-26", "category": "50.20.10"} | {"item_key": "forklift service"} | 11 rows, first {'month': '2025-01', 'supplier_name': '=SUM(A1) Traders', 'unit_price': 247.2, 'quantity': 129.0, 'lines': 1} |
| A-042 | trend | ties | {"date_from": "2025-02-11", "business_unit": "Lab \"North\"; 5% é"} | {"item_key": "pallet wrap 500mm"} | 0 rows |
| A-043 | trend | dominant | {"date_to": "2025-08-06", "business_unit": "(none)", "category": "UNCLASSIFIED"} | {"item_key": "cable tie 300mm"} | 0 rows |
| A-044 | trend | long_tail | {"date_from": "2025-03-11", "date_to": "2025-03-11", "business_unit": "(none)", "category": "30.10"} | {"item_key": "corrugated box 40x30"} | 1 rows, first {'month': '2025-03', 'supplier_name': 'Alpha Mega', 'unit_price': 1.0, 'quantity': 50.0, 'lines': 1} |
| A-045 | trend | unclassified | {"category": "UNCLASSIFIED"} | {"item_key": "no such item"} | 0 rows |
| A-046 | trend | multi_currency | {"date_from": "2025-03-26", "date_to": "2025-10-08", "business_unit": "Plant 1", "category": "50.20.10"} | {"item_key": "forklift service"} | 2 rows, first {'month': '2025-03', 'supplier_name': 'Delta Tools', 'unit_price': 247.2, 'quantity': 31.0, 'lines': 1} |
| A-047 | trend | credit_notes | {"category": "UNCLASSIFIED"} | {"item_key": "cable tie 300mm"} | 1 rows, first {'month': '2025-06', 'supplier_name': 'Falcon Logistics', 'unit_price': 0.06, 'quantity': 60.0, 'lines': 1} |
| A-048 | trend | zero_qty | {"date_from": "2025-03-18", "date_to": "2025-10-11", "business_unit": "Lab \"North\"; 5% é"} | {"item_key": "hex bolt m8"} | 1 rows, first {'month': '2025-10', 'supplier_name': 'Acme Fasteners', 'unit_price': 0.41, 'quantity': 114.0, 'lines': 1} |
| A-049 | trend | no_dates | {"business_unit": "HQ"} | {"item_key": "pallet wrap 500mm"} | 3 rows, first {'month': '2025-07', 'supplier_name': 'Acme Fasteners', 'unit_price': 12.88, 'quantity': 49.0, 'lines': 1} |
| A-050 | trend | one_month | {"date_from": "2025-05-08", "date_to": "2025-05-21", "business_unit": "(none)"} | {"item_key": "no such item"} | 0 rows |
| A-051 | trend | two_years | {"date_from": "2024-01-08", "date_to": "2025-12-28", "business_unit": "Lab \"North\"; 5% é", "category": "50"} | {"item_key": "forklift service"} | 4 rows, first {'month': '2025-03', 'supplier_name': 'Evergreen Oils', 'unit_price': 284.54, 'quantity': 92.0, 'lines': 1} |
| A-052 | trend | empty | {"date_from": "2025-06-15", "business_unit": "Plant 1"} | {"item_key": "hex bolt m8"} | 0 rows |
| A-053 | tail | one_supplier | {"date_to": "2025-05-27", "business_unit": "Lab \"North\"; 5% é", "category": "50.20"} | {"threshold": 0.8} | 0/1 tail suppliers, 0 |
| A-054 | tail | many | {"date_from": "2025-03-03", "date_to": "2025-03-03", "category": "UNCLASSIFIED"} | {"threshold": 0.95} | 0/1 tail suppliers, 0 |
| A-055 | tail | ties | {"business_unit": "Plant 1"} | {"threshold": 0.5} | 2/5 tail suppliers, 1250.0 |
| A-056 | tail | dominant | {"date_from": "2025-04-14", "date_to": "2025-10-06", "business_unit": "(none)", "category": "50"} | {"threshold": 0.8} | 0/1 tail suppliers, 0 |
| A-057 | tail | long_tail | {"date_from": "2025-01-01", "date_to": "2025-12-19", "business_unit": "(none)", "category": "60.20.10"} | {"threshold": 0.95} | 0/1 tail suppliers, 0 |
| A-058 | tail | unclassified | {"date_from": "2025-08-08", "business_unit": "(none)", "category": "10"} | {"threshold": 0.5} | 0/0 tail suppliers, 0 |
| A-059 | tail | multi_currency | {"date_from": "2025-01-01", "date_to": "2025-12-26", "business_unit": "Lab \"North\"; 5% é", "category": "50.20"} | {"threshold": 0.8} | 0/1 tail suppliers, 0 |
| A-060 | tail | credit_notes | {"date_from": "2025-07-14", "business_unit": "Lab \"North\"; 5% é", "category": "40.10.10"} | {"threshold": 0.95} | 0/1 tail suppliers, 0 |
| A-061 | tail | zero_qty | {"date_to": "2025-07-21", "category": "50.20"} | {"threshold": 0.5} | 1/2 tail suppliers, 37920.0 |
| A-062 | tail | no_dates | {"date_from": "2025-01-12", "date_to": "2025-12-27", "business_unit": "Lab \"North\"; 5% é", "category": "UNCLASSIFIED"} | {"threshold": 0.8} | 0/0 tail suppliers, 0 |
| A-063 | tail | one_month | {"business_unit": "(none)", "category": "10.30.10"} | {"threshold": 0.95} | 0/2 tail suppliers, 0 |
| A-064 | tail | two_years | {"date_from": "2024-07-01", "date_to": "2025-07-13", "business_unit": "(none)"} | {"threshold": 0.5} | 1/2 tail suppliers, 6821.03 |
| A-065 | tail | empty | {"business_unit": "Lab \"North\"; 5% é", "category": "10"} | {"threshold": 0.8} | 0/0 tail suppliers, 0 |
| A-066 | summary | one_supplier | {"date_from": "2025-05-27", "business_unit": "Lab \"North\"; 5% é", "category": "50.20"} | {} | total 2640.0, 1 lines |
| A-067 | summary | many | {"date_to": "2025-07-13", "category": "50.20.10"} | {} | total 93962.4, 5 lines |
| A-068 | summary | ties | {"date_from": "2025-01-10", "date_to": "2025-01-10", "business_unit": "Plant 1", "category": "UNCLASSIFIED"} | {} | total 0.0, 0 lines |
| A-069 | summary | dominant | {"business_unit": "(none)"} | {} | total 12607.78, 8 lines |
| A-070 | summary | long_tail | {"date_from": "2025-03-05", "date_to": "2025-09-13", "business_unit": "(none)"} | {} | total 906.83, 3 lines |
| A-071 | summary | unclassified | {"date_from": "2025-01-05", "date_to": "2025-12-26", "business_unit": "Lab \"North\"; 5% é", "category": "10"} | {} | total 0.0, 0 lines |
| A-072 | summary | multi_currency | {"date_to": "2025-07-05", "business_unit": "Lab \"North\"; 5% é", "category": "40"} | {} | total 17837.36, 3 lines |
| A-073 | summary | credit_notes | {"date_from": "2025-01-03", "date_to": "2025-12-27", "category": "50"} | {} | total 331848.0, 14 lines |
| A-074 | summary | zero_qty | {"date_from": "2025-07-21", "business_unit": "Plant 2", "category": "50.20.10"} | {} | total 31680.0, 1 lines |
| A-075 | summary | no_dates | {"date_to": "2025-07-20", "business_unit": "(none)", "category": "UNCLASSIFIED"} | {} | total 0.0, 0 lines |
| A-076 | summary | one_month | {"date_from": "2025-05-14", "business_unit": "(none)"} | {} | total 1686.05, 4 lines |
| A-077 | summary | two_years | {"date_to": "2025-01-08", "business_unit": "Lab \"North\"; 5% é"} | {} | total 41847.12, 22 lines |
| A-078 | summary | empty | {"date_from": "2025-06-15", "date_to": "2025-06-15", "business_unit": "Lab \"North\"; 5% é"} | {} | total 0.0, 0 lines |
| A-079 | drill | one_supplier | {"date_from": "2025-09-03", "date_to": "2025-09-03", "category": "40"} | {} | 1 lines, total 4060.0 |
| A-080 | drill | many | {"business_unit": "HQ", "category": "50.20"} | {"supplier": "Evergreen Oils"} | 1 lines, total 33696.0 |
| A-081 | drill | ties | {"date_from": "2025-01-10", "date_to": "2025-03-12", "business_unit": "(none)", "category": "10.10.10"} | {} | 0 lines, total 0.0 |
| A-082 | drill | dominant | {"date_from": "2025-01-01", "date_to": "2025-12-20", "business_unit": "Lab \"North\"; 5% é", "category": "UNCLASSIFIED"} | {"month": "2025-08"} | 1 lines, total 1185.75 |
| A-083 | drill | long_tail | {"date_from": "2025-05-14", "business_unit": "Lab \"North\"; 5% é"} | {"item": "printer paper a4"} | 2 lines, total 918.03 |
| A-084 | drill | unclassified | {"date_to": "2025-08-08", "business_unit": "Lab \"North\"; 5% é"} | {"file": "a.csv"} | 5 lines, total 40074.6 |
| A-085 | drill | multi_currency | {"date_to": "2025-07-05"} | {} | 41 lines, total 100435.63 |
| A-086 | drill | credit_notes | {"date_from": "2025-06-26", "date_to": "2025-06-26", "business_unit": "Plant 1", "category": "50"} | {"supplier": "Café Müller GmbH"} | 1 lines, total 7200.0 |
| A-087 | drill | zero_qty | {"date_from": "2025-07-11", "date_to": "2025-07-11", "business_unit": "(none)", "category": "50.20"} | {} | 0 lines, total 0.0 |
| A-088 | drill | no_dates | {"date_from": "2025-02-01", "date_to": "2025-02-01", "business_unit": "(none)", "category": "30.10.10"} | {"month": "2025-02"} | 0 lines, total 0.0 |
| A-089 | drill | one_month | {"business_unit": "Lab \"North\"; 5% é", "category": "UNCLASSIFIED"} | {"item": "hydraulic oil 20l"} | 0 lines, total 0.0 |
| A-090 | drill | two_years | {"date_from": "2024-07-01", "date_to": "2025-07-13", "business_unit": "Lab \"North\"; 5% é"} | {"file": "a.csv"} | 17 lines, total 59745.16 |
| A-091 | drill | empty | {"date_from": "2025-06-15", "date_to": "2025-06-15"} | {} | 0 lines, total 0.0 |
| A-092 | export | one_supplier | {"date_from": "2025-05-27", "business_unit": "Plant 1"} | {"view": "top"} | top CSV, 1 rows |
| A-093 | export | many | {"date_to": "2025-07-13", "business_unit": "(none)", "category": "40"} | {"level": 2, "view": "count"} | count CSV, 2 rows |
| A-094 | export | ties | {"date_from": "2025-01-10", "date_to": "2025-01-10", "business_unit": "Lab \"North\"; 5% é", "category": "10.10"} | {"view": "tail"} | tail CSV, 0 rows |
| A-095 | export | dominant | {"category": "50.20.10"} | {"item_key": "forklift service", "view": "trend"} | trend CSV, 4 rows |
| A-096 | export | long_tail | {"date_from": "2025-03-05", "date_to": "2025-09-13", "business_unit": "Lab \"North\"; 5% é", "category": "UNCLASSIFIED"} | {"view": "lines"} | lines CSV, 0 rows |
| A-097 | export | unclassified | {"date_from": "2025-01-05", "date_to": "2025-12-26"} | {"view": "tree"} | tree CSV, 1 rows |
| A-098 | export | multi_currency | {"date_from": "2025-03-26", "date_to": "2025-10-08", "business_unit": "Plant 1"} | {"view": "top"} | top CSV, 5 rows |
| A-099 | export | credit_notes | {"date_from": "2025-01-03", "date_to": "2025-12-27", "business_unit": "(none)"} | {"level": 2, "view": "count"} | count CSV, 6 rows |
| A-100 | export | zero_qty | {"date_from": "2025-07-21", "business_unit": "(none)", "category": "10"} | {"view": "tail"} | tail CSV, 1 rows |
| A-101 | export | no_dates | {"date_to": "2025-07-20", "business_unit": "Lab \"North\"; 5% é", "category": "40.10"} | {"item_key": "hydraulic oil 20l", "view": "trend"} | trend CSV, 2 rows |
| A-102 | export | one_month | {"date_from": "2025-05-06", "date_to": "2025-05-06", "business_unit": "Lab \"North\"; 5% é", "category": "20.20.10"} | {"view": "lines"} | lines CSV, 1 rows |
| A-103 | export | two_years | {"date_from": "2024-04-16", "date_to": "2024-04-16", "category": "UNCLASSIFIED"} | {"view": "tree"} | tree CSV, 1 rows |
| A-104 | export | empty | {"date_from": "2025-06-15", "date_to": "2025-06-15", "business_unit": "Plant 1"} | {"view": "top"} | top CSV, 0 rows |
| A-105 | count | one_supplier | {"business_unit": "Nonexistent Unit"} | {"level": 3} | 0 rows |
| A-106 | count | many | {"business_unit": "Plant 3"} | {"level": 1} | 0 rows |
| A-107 | count | ties | {"category": "30.10.10"} | {"level": 2} | 0 rows |
| A-108 | count | dominant | {"category": "99.99.99"} | {"level": 3} | 0 rows |
| A-109 | count | long_tail | {"date_from": "2000-01-01", "date_to": "2000-01-31"} | {"level": 1} | 0 rows |
| A-110 | count | unclassified | {"date_from": "2025-12-26", "date_to": "2025-01-05"} | {"level": 2} | 0 rows |
| A-111 | drill | multi_currency | {"business_unit": "Nonexistent Unit", "category": "50.20.10"} | {} | 0 lines, total 0.0 |
| A-112 | drill | credit_notes | {"business_unit": "Plant 3"} | {"month": "2025-08"} | 0 lines, total 0.0 |
| A-113 | drill | zero_qty | {"category": "70.20.10"} | {"item": "printer paper a4"} | 0 lines, total 0.0 |
| A-114 | drill | no_dates | {"category": "99.99.99"} | {"file": "a.csv"} | 0 lines, total 0.0 |
| A-115 | drill | one_month | {"date_from": "2000-01-01", "date_to": "2000-01-31"} | {} | 0 lines, total 0.0 |
| A-116 | drill | two_years | {"date_from": "2025-12-28", "date_to": "2024-01-08"} | {"supplier": "Evergreen Oils"} | 0 lines, total 0.0 |
| A-117 | export | empty | {"business_unit": "Nonexistent Unit"} | {"level": 2, "view": "count"} | count CSV, 0 rows |
| A-118 | export | one_supplier | {"business_unit": "Plant 3"} | {"view": "tail"} | tail CSV, 0 rows |
| A-119 | export | many | {"category": "70.20.10"} | {"item_key": "cable tie 300mm", "view": "trend"} | trend CSV, 0 rows |
| A-120 | export | ties | {"category": "99.99.99"} | {"view": "lines"} | lines CSV, 0 rows |
| A-121 | export | dominant | {"date_from": "2000-01-01", "date_to": "2000-01-31"} | {"view": "tree"} | tree CSV, 0 rows |
| A-122 | export | long_tail | {"date_from": "2025-12-19", "date_to": "2025-01-01"} | {"view": "top"} | top CSV, 0 rows |
| A-123 | summary | unclassified | {"business_unit": "Nonexistent Unit"} | {} | total 0.0, 0 lines |
| A-124 | summary | multi_currency | {"business_unit": "Plant 3"} | {} | total 0.0, 0 lines |
| A-125 | summary | credit_notes | {"category": "70.20.10"} | {} | total 0.0, 0 lines |
| A-126 | summary | zero_qty | {"category": "99.99.99"} | {} | total 0.0, 0 lines |
| A-127 | summary | no_dates | {"date_from": "2000-01-01", "date_to": "2000-01-31"} | {} | total 0.0, 0 lines |
| A-128 | summary | one_month | {"date_from": "2025-05-28", "date_to": "2025-05-01"} | {} | total 0.0, 0 lines |
| A-129 | tail | two_years | {"business_unit": "Nonexistent Unit"} | {"threshold": 0.95} | 0/0 tail suppliers, 0 |
| A-130 | tail | empty | {"business_unit": "Plant 1"} | {"threshold": 0.5} | 0/0 tail suppliers, 0 |
| A-131 | tail | one_supplier | {"category": "70.20.10"} | {"threshold": 0.8} | 0/0 tail suppliers, 0 |
| A-132 | tail | many | {"category": "99.99.99"} | {"threshold": 0.95} | 0/0 tail suppliers, 0 |
| A-133 | tail | ties | {"date_from": "2000-01-01", "date_to": "2000-01-31"} | {"threshold": 0.5} | 0/0 tail suppliers, 0 |
| A-134 | tail | dominant | {"date_from": "2025-12-20", "date_to": "2025-01-01"} | {"threshold": 0.8} | 0/0 tail suppliers, 0 |
| A-135 | top | long_tail | {"business_unit": "Nonexistent Unit"} | {"limit": 50} | 0 rows |
| A-136 | top | unclassified | {"business_unit": "Plant 3"} | {"limit": 1} | 0 rows |
| A-137 | top | multi_currency | {"category": "70.20.10"} | {"limit": null} | 0 rows |
| A-138 | top | credit_notes | {"category": "99.99.99"} | {"limit": 50} | 0 rows |
| A-139 | top | zero_qty | {"date_from": "2000-01-01", "date_to": "2000-01-31"} | {"limit": 1} | 0 rows |
| A-140 | top | no_dates | {"date_from": "2025-12-27", "date_to": "2025-01-12"} | {"limit": null} | 0 rows |
| A-141 | tree | one_month | {"business_unit": "Nonexistent Unit"} | {} | 0 rows |
| A-142 | tree | two_years | {"business_unit": "Plant 3"} | {} | 0 rows |
| A-143 | tree | empty | {"category": "10.10.10"} | {} | 0 rows |
| A-144 | tree | one_supplier | {"category": "99.99.99"} | {} | 0 rows |
| A-145 | tree | many | {"date_from": "2000-01-01", "date_to": "2000-01-31"} | {} | 0 rows |
| A-146 | tree | ties | {"date_from": "2025-03-12", "date_to": "2025-01-10"} | {} | 0 rows |
| A-147 | trend | dominant | {"business_unit": "Nonexistent Unit"} | {"item_key": "safety gloves l"} | 0 rows |
| A-148 | trend | long_tail | {"business_unit": "Plant 3"} | {"item_key": "corrugated box 40x30"} | 0 rows |
| A-149 | trend | unclassified | {"category": "10.10.10"} | {"item_key": "hydraulic oil 20l"} | 0 rows |
| A-150 | trend | multi_currency | {"category": "99.99.99"} | {"item_key": "no such item"} | 0 rows |
| A-151 | trend | credit_notes | {"date_from": "2000-01-01", "date_to": "2000-01-31"} | {"item_key": "forklift service"} | 0 rows |
| A-152 | trend | zero_qty | {"date_from": "2025-12-24", "date_to": "2025-01-02"} | {"item_key": "cable tie 300mm"} | 0 rows |
