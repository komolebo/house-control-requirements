# Requirements repo: rules for Claude

The .sdoc files in requirements/ are the only source of truth.
output/index/req-index.txt is generated from them: never edit it.

1. Before reading or changing requirements, run `./index.sh -q`.
2. Find requirements in the index (`./index.sh --find <UID or text>`), not by
   reading whole .sdoc files. Open an .sdoc only at the line the index gives.
3. Edit only the .sdoc files.
4. After editing, run `./index.sh` again and fix every error it reports.
