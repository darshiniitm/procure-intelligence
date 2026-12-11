# Eval universe (generated from universe.toml; do not edit)

## A. Analytics questions (M6 dashboards, drill-down, export)

Golden standard: Computed by a plain-Python oracle from the planted rows

152 cases; 104 core cells; all pairs covered.

**question** (crossed in full)

- `tree`: Spend by category tree: where the money goes, by level
- `top`: Top suppliers with share of spend
- `count`: Suppliers per category: how fragmented each category is
- `trend`: Price trend per item, by month and supplier
- `tail`: Tail spend: how much sits with the long tail of suppliers
- `summary`: Headline totals, unclassified spend, date range
- `drill`: Drill-down: the lines behind a number, and their source row
- `export`: CSV export of a view

**data_shape** (crossed in full)

- `one_supplier`: A single supplier
- `many`: Many suppliers, distinct spend
- `ties`: Several suppliers with exactly equal spend
- `dominant`: One supplier above 80% of spend
- `long_tail`: A few large suppliers and a long tail of tiny ones
- `unclassified`: No line has a category
- `multi_currency`: Lines in several currencies, converted to base
- `credit_notes`: Negative amounts (credit notes) mixed in
- `zero_qty`: Zero or missing quantities and prices
- `no_dates`: Some or all lines have no date
- `one_month`: All spend inside one month
- `two_years`: 24 months of spend
- `empty`: No spend lines at all

**date_range** (pairwise)

- `none`: No date filter
- `inside`: A range strictly inside the data
- `boundaries`: From the exact first day to the exact last day
- `from_only`: Open-ended: from a date, no end
- `to_only`: Open-ended: up to a date, no start
- `reversed`: From is after to
- `outside`: A range with no data in it
- `single_day`: One day only

**business_unit** (pairwise)

- `none`: No business unit filter
- `with_data`: A unit that has spend
- `without_data`: A real unit name with no spend in this range
- `unassigned`: The '(none)' bucket for lines without a unit
- `unknown`: A name that does not exist
- `odd_chars`: Name with quotes, accents, % and ;

**category** (pairwise)

- `none`: No category filter
- `l1`: A level 1 code
- `l2`: A level 2 code
- `l3`: A level 3 code
- `unclassified`: UNCLASSIFIED
- `no_spend`: A valid code with no spend
- `unknown`: A code that is not in the taxonomy

**limit** (pairwise, only for top)

- `one`: limit = 1
- `default`: default (20)
- `over`: larger than the number of suppliers

**level** (pairwise, only for count)

- `l1`: level 1
- `l2`: level 2
- `l3`: level 3 (default)

**threshold** (pairwise, only for tail)

- `low`: 0.5
- `default`: 0.8 (default)
- `high`: 0.95

**item_choice** (pairwise, only for trend)

- `one_supplier`: An item bought from one supplier only
- `several_suppliers`: An item bought from several suppliers
- `one_month`: An item bought in a single month
- `many_months`: An item bought across many months
- `unknown`: An item key that does not exist

**drill_by** (pairwise, only for drill)

- `all`: All lines
- `supplier`: Lines of one supplier
- `category`: Lines of one category
- `month`: Lines of one month
- `item`: Lines of one item
- `file`: Lines of one source file

**export_view** (pairwise, only for export)

- `tree`: category-tree
- `top`: top-suppliers
- `count`: supplier-count
- `tail`: tail-spend
- `trend`: price-trend
- `lines`: lines

## B. Column mapping for tabular files (CSV, XLSX)

Golden standard: The true field-to-column mapping and the true parsed rows from the generator

54 cases; 35 core cells; all pairs covered.

**header_layout** (crossed in full)

- `clean`: Clear standard headers
- `synonyms`: Synonyms: vendor, payee, party, narration
- `abbreviations`: Abbreviations: qty, uom, amt, po no.
- `offset`: Title rows above the header row
- `junk_columns`: Blank and irrelevant columns between real ones
- `duplicate_names`: Two columns with the same header
- `no_headers`: No header row at all

**file_shape** (crossed in full)

- `csv`: CSV
- `xlsx_one`: XLSX, one sheet
- `xlsx_many`: XLSX, several sheets, data not on the first
- `totals_row`: A totals row at the bottom
- `merged_cells`: Merged cells in the header or body

**missing_field** (pairwise)

- `none`: All fields present
- `unit_price`: No unit price column
- `quantity`: No quantity column
- `date`: No date column
- `currency`: No currency column
- `supplier`: No supplier column

**date_format** (pairwise)

- `iso`: 2025-03-07
- `dayfirst`: 07/03/2025 meaning 7 March
- `us`: 03/07/2025 meaning 7 March
- `text_month`: 7 Mar 2025
- `excel_serial`: Excel serial number
- `mixed`: Two formats in one column

**number_format** (pairwise)

- `plain`: 1234.56
- `thousands`: 1,234.56
- `european`: 1.234,56
- `symbol`: $1,234.56 or EUR 1.234,56
- `parentheses`: (1,234.56) meaning negative
- `text_number`: Numbers stored as text with spaces

**currency_placement** (pairwise)

- `column`: Currency in its own column
- `in_amount`: Currency inside the amount text
- `implicit`: No currency, one currency assumed

## C. PDF invoice extraction

Golden standard: The true invoice lines and total from the generator

30 cases; 0 core cells; all pairs covered.

**source_quality** (pairwise)

- `digital`: Digital text PDF
- `clean_scan`: Clean scan
- `skewed`: Scan rotated a few degrees
- `low_res`: Low resolution scan
- `annotated`: Scan with a handwritten note on it

**layout** (pairwise)

- `one_table`: One ruled table
- `multi_page`: Table continues across pages
- `no_rules`: Table without ruling lines
- `no_prices`: Lines without prices
- `discount_tax`: Discount and tax rows after the lines
- `no_total`: No invoice total printed

**currency_language** (pairwise)

- `usd`: USD, English
- `other_symbol`: Another currency symbol
- `accented`: Accented supplier and item text

## D. Supplier name grouping

Golden standard: The true supplier each raw name belongs to, and whether a merge is expected, refused or sent to review

45 cases; 45 core cells; all pairs covered.

**pair_kind** (crossed in full)

- `case`: Same supplier: capitalisation differs
- `punctuation`: Same supplier: punctuation and spacing differ
- `legal_suffix`: Same supplier: Ltd / Inc / GmbH / LLC present or absent
- `and_symbol`: Same supplier: & versus and
- `abbreviation`: Same supplier: Intl, Mfg, Corp, Svcs
- `typo`: Same supplier: one or two typos
- `word_order`: Same supplier: words reordered
- `trailing_city`: Same supplier: location appended
- `accents`: Same supplier: accents differ
- `dba`: Same supplier: trading name versus registered name
- `acronym`: Same supplier: acronym versus full name
- `shared_word`: Different suppliers sharing a distinctive word
- `same_name_other_country`: Different suppliers, same name, different country
- `parent_subsidiary`: Parent and subsidiary, treated as separate
- `similar_same_category`: Different suppliers, similar names, same category

**prior_decision** (crossed in full)

- `none`: No earlier user decision
- `user_merged`: User earlier merged them (must stay merged)
- `user_split`: User earlier split them (must stay apart)

**country_info** (pairwise)

- `absent`: No country information
- `same`: Same country on both
- `different`: Different countries

**volume** (pairwise)

- `single`: One line per name
- `many`: Many lines per name, uneven

## E. Spend classification

Golden standard: The true leaf category, plus any acceptable alternatives, and whether review is expected

40 cases; 30 core cells; all pairs covered.

**description_type** (crossed in full)

- `clear`: Clear item name
- `generic`: Generic: misc supplies, general items
- `sku_only`: A code or SKU with no words
- `abbreviation`: Heavy abbreviation: VFD, PPE, MRO
- `very_short`: One word
- `long`: A long sentence with several things
- `two_languages`: Mixed language
- `service_vs_goods`: Could be a service or a good
- `supplier_conflict`: Item unlike what this supplier usually sells
- `off_taxonomy`: Something the taxonomy has no home for

**depth** (crossed in full)

- `l1`: Item belongs under a level 1 area only roughly
- `l2`: Item clearly fits a level 2 group
- `l3`: Item clearly fits one leaf category

**prior_knowledge** (pairwise)

- `nothing`: Nothing known
- `rule`: A user rule applies
- `cache`: Seen before, cached
- `correction`: A user correction exists for it

**supplier_context** (pairwise)

- `matching`: Supplier's business matches the item
- `absent`: No supplier information
- `misleading`: Supplier's business points elsewhere
