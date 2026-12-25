# Second examples

Writes a second example sentence for each idiom in the "Idioms and Phrases" deck, using
[Ollama](https://ollama.com) 0.40.4 or later on the laptop with `gemma4:26b` and `nimble`.

```
./export_idioms.py                       # Anki open; refresh idioms.json first
cd examples && ./gen_examples.py         # about 1-1.5 hours; Ctrl+C and rerun to resume; -n N looks at the first N only
./attach_examples.py                     # Anki open, backed up; -n 10 to try ten first
```

`gen_examples.py` writes `data/examples.json`, using the glosses in `../definitions/data/glosses.json`.
`attach_examples.py` only adds and fills the `Another example` field and leaves examples you edit in Anki alone.
Adding the field makes Anki ask for a one-way sync: sync other devices first, then choose Upload.

To show the field on tap, add this to the card back by hand (Anki uses the field name as the link text):

```
{{#Another example}}{{hint:Another example}}{{/Another example}}
```

## Decisions (December 2026)

- **`Example` is never changed.** Rewrites were clearer (`trial.py`, 40 idioms: a model guessed the hidden idiom's
  meaning 90% of the time, against 67% for the originals), but a second example keeps the original too.
- **`nimble` checks only for wrong use**, rejecting at 20% or more. On 68 sentences it caught 9 of 12 bad ones and
  rejected 1 good one; the cutoff was chosen on those same sentences. Awkward wording gets through.
- **Not used:** guessing the hidden meaning as a filter. On 40 idioms (`data/guess_test.json`) 9 of its 16 rejections
  were good sentences. A code check for words shared with the gloss was also too strict.
- **No manual review.** An example that still fails after two rewrites is dropped.
