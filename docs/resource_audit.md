# Resource Audit — Japanese Core Vocabulary MVP

## Primary corpus sources (open)
- **BCCWJ / NINJAL**: balanced modern written Japanese corpus (books, magazines, news, blogs, forums, textbooks, legal, etc.).
- **OPUS / OpenSubtitles**: conversational frequency to correct formal‑written bias.

## Morphology & lemmatization
- **UniDic**: NINJAL’s official dictionary line for Japanese corpus analysis; provides canonical dictionary forms and readings.
- **SudachiPy**: modern morphological analyzer with normalized forms.
- **MeCab**: classic analyzer; strong with UniDic (planned for cross‑check).

## Cross‑checks
- **wordfreq**: sanity‑check frequency proxy (not the master source).

## Notes
- MVP uses wordfreq candidates + SudachiPy lemmatization.
- Next: replace proxy frequency with BCCWJ + OpenSubtitles ingestion.
