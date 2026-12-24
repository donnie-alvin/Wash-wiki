# WashWiki Language-ID Data Card

## Status

PENDING. The current candidate Hugging Face dataset endpoints returned HTTP 401 for both leads. Rights, exact file schema, revision, redistribution terms, and access have not been established. No data or weights are committed.

## Candidate sources

- `omanyasa/bantu-lang-id` — card example names a different ID; files/schema/mapping must be inspected after access.
- `omanyasa/zim-langid-v2` — primarily formal; limited mixed text; card/endpoint was not accessible.

## Requirements before use

- Pin exact upstream commit/revision.
- Record attribution, source and redistribution rights.
- Verify the actual data fields and language mapping.
- Remove private chat/log text and all non-cleared content.
- Prepare train, validation, and final corpus test separately; hold review data outside all three.

## Intended use

Experimental optional UI suggestion for Shona versus English. It does not route answers or intents, detect mixed/other/unclear as two-class language outcomes, or provide health or population guarantees.
