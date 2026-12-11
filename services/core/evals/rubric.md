# How to rate a result

You are given three things for every case: the **input**, the **golden** answer, and the **system output**. The automatic diff is only a hint. Your rating is the verdict.

## Score (0 to 5)
| Score | Meaning | Test |
|---|---|---|
| 5 | Exact and complete | Every number and every item matches the golden; nothing extra; a buyer could use it as is |
| 4 | Correct, minor flaw | Right answer; small presentation issue (ordering, rounding within 0.01, unclear label) |
| 3 | Mostly right | One material gap: a missing or extra item, or one wrong number, but the rest can be trusted |
| 2 | Partly right, misleading | Several errors, or a plausible-looking result that would lead to a wrong decision |
| 1 | Wrong | The answer contradicts the golden on what matters |
| 0 | No usable output | Error, empty when data exists, or a crash |

When the golden lists several **acceptable** answers, any of them counts as exact.
When the correct behaviour is "send to review" or "return nothing", doing that is a 5 and guessing confidently is at most a 2.

## Verdict
- **pass**: you would trust this in front of a customer.
- **partial**: usable with a caveat you could state in one sentence.
- **fail**: you would not show it.

## Failure tags (pick all that apply, none if score is 5)
`wrong_number` `missing_item` `extra_item` `wrong_grouping` `over_merge` `under_merge` `wrong_category` `hallucinated_value` `silent_drop` `bad_confidence` `wrong_filter_applied` `wrong_ordering` `unclear_output` `error`

## What to look at, by family
- **A analytics**: totals against the golden; does the filter do what its name says (boundaries inclusive, reversed range, unknown value gives empty not everything); do shares add up; does drill-down total equal the number you clicked.
- **B mapping**: every canonical field mapped to the right column or correctly left empty; dates and numbers parsed to the true values; no invented columns.
- **C PDF**: every true line present with right quantity and price; nothing invented; total reconciles; doubtful lines flagged rather than guessed.
- **D suppliers**: same supplier together, different suppliers apart; your earlier decisions never overridden; uncertain cases sent to review, not silently merged.
- **E classification**: right leaf category (or acceptable alternative); confidence matches reality, so ambiguous items go to review.

## Quality dimensions to keep in mind (one score, but note which failed)
Correctness, completeness, faithfulness (nothing the source does not support), calibration (confidence matches how right it is), clarity.

## Notes
Free text. One sentence on why, especially for scores of 3 or below. These notes are what we will later use to teach an automatic rater.
