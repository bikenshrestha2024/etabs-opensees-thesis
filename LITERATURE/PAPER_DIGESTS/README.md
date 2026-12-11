# Paper digests

Plain-text summaries of supplied papers, written so that any reader can use them: a person, Claude, Codex, ChatGPT, Gemini, DeepSeek or any other assistant. The files are UTF-8 Markdown, CSV and JSON with no tool-specific syntax.

## Files
- `L###_digest.md`: one paper. The first lines are `Key: value` (ID, DOI, Title, Authors, Journal, Year, Topic, Thesis_relevance, Read_status, Read_basis, Pages, SHA256, Licence_note, Code_use), then a blank line, then four sections: what the paper does, numbers taken from the text that was read, why it matters for the thesis, and what was not verified.
- `INDEX.csv`, `INDEX.json`: the same headers for all digests, built by `tools/build_paper_digest_index.py`.
- The ID is the row ID in `../MASTER_LITERATURE_INDEX.csv`, which holds the full bibliographic record.

## Rules for any reader
1. `Read_basis` says what was actually read. `NOT_READ_IN_FULL` means numbers outside the "Numbers taken from the text I read" section are unknown, not absent.
2. A digest is a paraphrase and a reading aid. Check a number against the paper (DOI link in the digest) before it goes into the thesis or the code.
3. The PDFs are private uploads and are not in the repository. The `SHA256` identifies the copy that was read.
4. `Code_use: none` means no value from the paper is registered in code. Registering a literature value follows `../../engineering/rules/LITERATURE_VALUES_AND_NLTHA.md`.
5. Do not mark a paper as read in full unless every page was read; update `Read_basis` and the master index together.
6. Where a paper's publisher notice reserves text and data mining or AI training rights (L018, L021, L023, L176, L177, L178 among the supplied files), its digest holds metadata and a topic pointer only, and its numbers must be read from the paper.
7. Run `python tools/build_paper_digest_index.py` after editing a digest.

See also the [Elsevier reading list](../ELSEVIER_READING_LIST.html) and the [master index](../MASTER_LITERATURE_INDEX.csv).
