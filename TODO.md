# TODO

Open work only: one short line per item. A commit that finishes an item deletes its line. Design notes and measurements
belong in the changelog entry or in `CLAUDE.md`, not here.

## The 1.3 line (opened by 1.3.0; every later change in the line is a patch)

- Fix: a PDF with a good Russian or Kazakh text layer comes out as OCR gibberish, reported as done. `plan_native_pages`
  compares the layer with an OCR sample in `--lang` (`eng` by default), and no word matches. Keep the layer when that
  language cannot write its script, and name the `--lang` to give. Until then: `--lang rus+kaz` or `--ocr off`.

## Not in the 1.3 line

- A local vision model for describing images: opt-in only, generated text labelled as generated, the default path stays
  model-free.
- The Office gaps listed in `CLAUDE.md`.
