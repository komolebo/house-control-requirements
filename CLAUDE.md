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
