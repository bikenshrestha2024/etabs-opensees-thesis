# tools/build_paper_digest_index.py

Reads every `LITERATURE/PAPER_DIGESTS/L###_digest.md`, checks that each has the required header keys and that its ID and DOI match `LITERATURE/MASTER_LITERATURE_INDEX.csv`, and writes `INDEX.csv` and `INDEX.json` beside them.

- A digest header is plain `Key: value` lines ending at the first blank line, so any tool or language model can read it without special syntax.
- Digests are paraphrases with the read basis stated. They are reading aids, not evidence about a model value, and never replace the paper.
- No network and no PDF is opened. Run `python tools/build_paper_digest_index.py` after adding or editing a digest.
