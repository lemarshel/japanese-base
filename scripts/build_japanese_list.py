import argparse
import csv
import json
import os
import re
from collections import defaultdict

from wordfreq import top_n_list
from sudachipy import dictionary, tokenizer as sudachi_tokenizer
import jaconv
from transformers import MarianMTModel, MarianTokenizer

JP_RE = re.compile(r'^[\u3040-\u30ff\u4e00-\u9fff々ー]+$')

LEVEL_TARGETS = [500, 700, 700, 700, 650, 650, 600]

POS_LABELS = {
    'noun': 'noun',
    'verb': 'verb',
    'adjective': 'adjective',
    'adjective-na': 'adjective-na',
    'adverb': 'adverb',
    'pronoun': 'pronoun',
    'numeral': 'numeral',
    'determiner': 'determiner',
    'interjection': 'interjection',
    'conjunction': 'conjunction',
    'particle': 'particle',
    'other': 'other',
}

EXCLUDE_POS0 = {'記号'}

class Translator:
    def __init__(self, model_name='Helsinki-NLP/opus-mt-ja-en'):
        self.tokenizer = MarianTokenizer.from_pretrained(model_name)
        self.model = MarianMTModel.from_pretrained(model_name)

    def translate_batch(self, texts):
        batch = self.tokenizer(texts, return_tensors='pt', padding=True, truncation=True)
        gen = self.model.generate(**batch, max_length=64)
        return [t.strip() for t in self.tokenizer.batch_decode(gen, skip_special_tokens=True)]


def map_pos(m):
    pos = m.part_of_speech()
    pos0 = pos[0]
    pos1 = pos[1] if len(pos) > 1 else ''
    if pos0 == '名詞':
        if pos1 == '代名詞':
            return 'pronoun'
        if pos1 == '数詞':
            return 'numeral'
        return 'noun'
    if pos0 == '動詞':
        return 'verb'
    if pos0 == '形容詞':
        return 'adjective'
    if pos0 in ('形容動詞', '形状詞'):
        return 'adjective-na'
    if pos0 == '副詞':
        return 'adverb'
    if pos0 == '連体詞':
        return 'determiner'
    if pos0 == '感動詞':
        return 'interjection'
    if pos0 == '接続詞':
        return 'conjunction'
    if pos0 == '助詞':
        return 'particle'
    if pos0 == '助動詞':
        return 'aux'
    if pos0 in EXCLUDE_POS0:
        return 'exclude'
    return 'other'


def normalize_gloss(gloss):
    if not gloss:
        return ''
    gloss = gloss.strip()
    gloss = re.sub(r'\s+', ' ', gloss)
    return gloss


def get_reading(m):
    reading = m.reading_form()
    if reading and reading != '*':
        return jaconv.kata2hira(reading)
    return ''


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--target', type=int, default=4500)
    parser.add_argument('--candidates', type=int, default=20000)
    parser.add_argument('--out', default='data/words.json')
    parser.add_argument('--csv', default='data/words_full.csv')
    parser.add_argument('--cache', default='data/translation_cache.json')
    parser.add_argument('--no-translate', action='store_true')
    args = parser.parse_args()

    tokenizer = dictionary.Dictionary().create()
    mode = sudachi_tokenizer.Tokenizer.SplitMode.C

    token_list = [t for t in top_n_list('ja', args.candidates) if JP_RE.match(t)]

    lemma_stats = defaultdict(lambda: {'freq': 0.0, 'pos': None, 'tokens': set(), 'reading': ''})

    total_tokens = len(token_list)
    for idx, token in enumerate(token_list):
        morphs = tokenizer.tokenize(token, mode)
        if not morphs:
            continue

        lemma = None
        pos = None
        reading = ''

        if len(morphs) == 1:
            m = morphs[0]
            pos = map_pos(m)
            if pos in ('exclude', 'aux'):
                continue
            lemma = m.dictionary_form() if m.dictionary_form() != '*' else m.normalized_form()
            if not lemma:
                lemma = m.surface()
            reading = get_reading(m)
        else:
            # keep compound nouns if all noun-like
            all_nouns = True
            for m in morphs:
                if map_pos(m) not in ('noun', 'numeral', 'pronoun'):
                    all_nouns = False
                    break
            if all_nouns:
                lemma = token
                pos = 'noun'
                reading = ''.join([get_reading(m) for m in morphs])
            else:
                for m in morphs:
                    mp = map_pos(m)
                    if mp not in ('exclude', 'aux', 'other'):
                        pos = mp
                        lemma = m.dictionary_form() if m.dictionary_form() != '*' else m.normalized_form()
                        if not lemma:
                            lemma = m.surface()
                        reading = get_reading(m)
                        break

        if not lemma or not JP_RE.match(lemma):
            continue
        if pos in ('exclude', 'aux'):
            continue

        rank_weight = (total_tokens - idx) / total_tokens
        lemma_stats[lemma]['freq'] += rank_weight
        lemma_stats[lemma]['pos'] = pos
        lemma_stats[lemma]['tokens'].add(token)
        if reading and not lemma_stats[lemma]['reading']:
            lemma_stats[lemma]['reading'] = reading

    items = []
    for lemma, info in lemma_stats.items():
        pos = info['pos'] or 'other'
        items.append({
            'lemma': lemma,
            'pos': pos,
            'freq': info['freq'],
            'tokens': sorted(list(info['tokens'])),
            'reading': info['reading'],
        })

    items.sort(key=lambda x: x['freq'], reverse=True)
    items = items[: args.target]

    # levels
    levels = []
    idx = 0
    for level, count in enumerate(LEVEL_TARGETS, start=1):
        for _ in range(count):
            if idx >= len(items):
                break
            levels.append(level)
            idx += 1
    while len(levels) < len(items):
        levels.append(7)

    # translation cache
    cache = {}
    if os.path.exists(args.cache):
        with open(args.cache, 'r', encoding='utf-8') as f:
            cache = json.load(f)

    translator = None
    if not args.no_translate:
        translator = Translator()

    BATCH = 48
    for i, item in enumerate(items):
        lemma = item['lemma']
        if lemma in cache:
            continue
        if not translator:
            continue

        batch = []
        for j in range(i, min(i + BATCH, len(items))):
            if items[j]['lemma'] in cache:
                continue
            batch.append(items[j]['lemma'])
        if not batch:
            continue

        translated = translator.translate_batch(batch)
        for lemma_text, gloss in zip(batch, translated):
            cache[lemma_text] = normalize_gloss(gloss)
        with open(args.cache, 'w', encoding='utf-8') as f:
            json.dump(cache, f, ensure_ascii=False, indent=2)

    data = []
    for i, item in enumerate(items, start=1):
        lemma = item['lemma']
        reading = item['reading']
        if reading:
            romaji = jaconv.kana2alphabet(reading)
        else:
            romaji = ''
        gloss = cache.get(lemma, '')
        freq = item['freq']
        tier = 'A' if freq >= 0.9 else 'B' if freq >= 0.8 else 'C' if freq >= 0.7 else 'D'
        register = 'everyday' if freq >= 0.9 else 'mixed' if freq >= 0.8 else 'formal'
        data.append({
            'rank': i,
            'lemma': lemma,
            'kana_reading': reading,
            'romaji': romaji,
            'english': gloss,
            'pos': item['pos'],
            'level': levels[i-1] if i-1 < len(levels) else 7,
            'freq_score': round(freq, 6),
            'freq_tier': tier,
            'register': register,
            'tokens': item['tokens'],
        })

    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(args.out, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    with open(args.csv, 'w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(data[0].keys()))
        writer.writeheader()
        writer.writerows(data)

    print(f'Generated {len(data)} entries to {args.out}')


if __name__ == '__main__':
    main()
