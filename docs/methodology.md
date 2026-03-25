# Methodology — Japanese 4,500 Lemma MVP

## Overview
MVP builds a lemma‑based list using:
- wordfreq for candidate ranking (proxy frequency)
- SudachiPy for segmentation + lemmatization
- rule‑based cleanup for inflectional variants

## Canonical forms
- Verbs: dictionary form (e.g., 食べる)
- i‑adjectives: dictionary form (e.g., 高い)
- na‑adjectives: canonical dictionary headword (e.g., 静か)
- Nouns: base lemma
- Particles/adverbs: canonical base form

## Candidate generation
1. Pull top 20k Japanese tokens from wordfreq.
2. Filter Japanese script tokens.
3. Lemmatize with SudachiPy.
4. Aggregate per‑lemma frequency with rank‑based weights.

## Deduplication rules
- Conjugated forms collapse to dictionary lemma.
- Kana/kanji variants are merged into one canonical lemma when appropriate.
- Proper nouns removed.

## Ranking
- Sort by aggregated rank‑weighted frequency.
- Trim to **4,500** lemmas.
- Assign levels with target distribution: 500 / 700 / 700 / 700 / 650 / 650 / 600.

## Output schema
Each entry includes:
- `rank`, `lemma`, `kana_reading`, `romaji`, `english`, `pos`, `level`, `freq_score`, `freq_tier`, `register`, `tokens`

## Known gaps (next)
- Replace proxy frequency with BCCWJ + OpenSubtitles.
- Add RU translations, examples, audio.
