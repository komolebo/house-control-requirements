# Requirements repo: rules for Claude

The .sdoc files in requirements/ are the only source of truth.
output/index/req-index.txt is generated from them: never edit it.

1. Before reading or changing requirements, run `./index.sh -q`.
2. Find requirements in the index (`./index.sh --find <UID or text>`), not by
   reading whole .sdoc files. Open an .sdoc only at the line the index gives.
3. Edit only the .sdoc files.
4. After editing, run `./index.sh` again and fix every error it reports.

## Writing requirements

- In STATEMENT fields (requirements and section [TEXT]), refer to another
  requirement as an inline link with the UID as its text:
  `[LINK: CUS-OWN-014, CUS-OWN-014]`. StrictDoc renders links only in a
  multi-line field, so such a statement uses `STATEMENT: >>>` ... `<<<`.
- In COMMENT fields, write plain UIDs (no links).
- An inline link is navigation only; traceability stays in RELATIONS.
- COMMENT holds only open questions ("Open: ..."), "Later: ..." scope notes
  and non-obvious reasons. No dated change history: git keeps that.
- A long sentence with several semicolon-separated rules or items is
  written as a bullet list.

## Changing text and test coverage

- After changing the title or statement of an Approved requirement, set its
  STATUS to Draft and remove its TEST_COVERAGE line. The same goes for the
  title, steps or expected result of an Approved test case (STATUS only).
- Set STATUS to Approved, or set TEST_COVERAGE, only after Oleh agreed to it.
- TEST_COVERAGE is `Complete [code]` or `Not needed [code]: reason`, on one
  line after STATUS. Get the code from `./index.sh --coverage <UID>` after
  `./index.sh`.
- Before proposing Complete, list the rules in the text and the test case that
  checks each one. For a protocol requirement, also check that each part that
  uses it has a contract test; the script only checks that there is one.
