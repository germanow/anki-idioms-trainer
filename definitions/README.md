# Idiom definitions

Rewrites the wordy definitions ("This idiom means…", "If you…") in the "Idioms and Phrases" deck as short,
clear glosses, using [Ollama](https://ollama.com) 0.40.4 or later on the laptop with `gemma4:26b` and `nimble`.

```
./export_idioms.py                       # Anki open; refresh idioms.json first
cd definitions && ./gen_glosses.py       # Ctrl+C and rerun to resume; -n N looks at the first N only
./attach_glosses.py                      # Anki open, backed up; -n 10 to try ten first
```

`gen_glosses.py` writes `data/glosses.json`; `attach_glosses.py` adds the `Gloss` field, shows it on the card back and
fills it in. It leaves glosses you edit in Anki alone. Adding the field makes Anki ask for a one-way sync: sync
other devices first, then choose Upload.

## Decisions (December 2026)

- **`Definition` is never changed.** The gloss goes into a new `Gloss` field, and the card falls back to
  `Definition` when `Gloss` is empty.
- **No manual review of passes.** A gloss that still fails after two rewrites is dropped, not shown. The full run
  failed 59 of 3,680; Claude wrote those by hand (status `manual`).
- **Good definitions are left alone:** no preamble, no repeated idiom, 25 words at most. This protects hand-written ones.
- **Style: clear and short.** Tighten a clear definition; explain a vague one using the example and the
  idiom's usual meaning. 16 words at most, never pad with near-synonyms.
- **One word from the idiom is allowed** when the definition needs it. Banning every word lost meaning
  ("walk the plank" lost "walk").
- **Code checks the form, `nimble` checks the meaning.** It rejects a gloss at 50% or more for "wrong" or "contradicts".

## Why

Styles, judged by reading 40 idioms (`styles_trial.py`):

| Style | Average words | Flawed or vague |
|---|---|---|
| Original | 12.3 | – |
| Shorter: nothing beyond the original | 6.6 | 10 |
| Clearer: explains more | 12.1 | 11 |
| **Clearer and shorter** | **6.9** | **5** |

- **Final check on 100 unseen idioms:** 96 rewritten, 4 left alone, none failed; about 7 had small flaws and none was badly wrong.
- **Writer:** `gemma4:26b` was about as good as `gemma4:31b` and four times faster.
- **Checker, "is this wrong?"** (`check_styles.py`): `nimble` and `clef` each caught 25 of 25 planted errors and rejected
  2 of 40 glosses, but `nimble` was five times faster. The planted errors were fairly obvious, so small slips get through.
- **Checker, "was anything lost or added?"** (`check_trial.py`): `clef` was best, but this question suits only
  the "shorter" style, because it also rejects improvements.
- `clef` runs out of memory on the 12 GB GPU unless its context is limited (`num_ctx` 2048, `num_batch` 512).
- **Not used:** classifying the idiom type before writing. `nimble` got 25 of 30 right, no better than Gemma alone.
