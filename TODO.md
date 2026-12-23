# TODO

Open work only: one short line per item. A commit that finishes an item deletes its line. Design notes and measurements
belong in the changelog entry or in `CLAUDE.md`, not here.

## The 1.3 line (opened by 1.3.0; every later change in the line is a patch)

- A scanned page read in the wrong language (`--lang`) comes out as gibberish and is reported as done. Tesseract's own
  confidence shows it (v1.3.14 uses it for the text-layer check): warn, and name the page.

## Not in the 1.3 line

- A local vision model for describing images: opt-in only, generated text labelled as generated, the default path stays
  model-free.
- The Office gaps listed in `CLAUDE.md`.
