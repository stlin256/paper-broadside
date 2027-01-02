Evidence files
- witness.py is the pure-standard-library AST witness. It fetches and hash-checks the pinned source, executes the real `gen` function with protocol-compatible stand-ins, and checks one- and two-field output objects.
- witness-output.txt is the raw output from the witness run.
- source-checks.txt records fixed URLs, commit, line locations, HTTP statuses, hashes, and page-level paper notes.
- dedup-proof.txt records the four required duplicate checks.
- interactive-card-record.md and share-card.txt record the formatter output and its exact digest. Browser checks are pending.
