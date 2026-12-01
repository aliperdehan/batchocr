# TODO

Open work only: one short line per item. A commit that finishes an item deletes its line. Design notes and measurements
belong in the changelog entry or in `CLAUDE.md`, not here.

## The 1.3 line (opened by 1.3.0; every later change in the line is a patch)

- [ ] `--tesseract-path FILE`: run exactly this Tesseract program wherever batchocr runs `tesseract` (one helper that every
  call uses, plus the language-list check). Today the program is found by its bare name `tesseract`, so a copy named
  `tesseract-5` is silently ignored and the system's Tesseract runs instead. A file that is not executable is an error with
  a message, never a silent fallback. pdfmd forwards its own `--tesseract-path` to it.
- [ ] `--pages 1,3,5-8`: only these pages of a PDF, in text and Markdown mode (a page number out of range is an error that
  names the range).
- [ ] Standard input: `-` as the input reads one document from stdin and writes to stdout (the format is sniffed, or
  `--from` says it).
- [ ] URL inputs: `https://...` (and `http://`) are downloaded to a temporary file, then handled like a local file. No new
  dependency; a size limit and a timeout, both settings; no other scheme; the file name comes from the URL path.
- [ ] `--extract-images DIR` as another spelling of `--export-images` (same behaviour, the folder named by the option).
- [ ] A folder as input in Markdown mode: check what a directory run does today, then make `--to md` behave the same way.
- [ ] Markdown: a figure caption is written after the page's body text; it belongs where the figure sits.
- [ ] Markdown: a caption wrapped over several lines becomes one paragraph per line; it should be one paragraph.
- [ ] Markdown: soft hyphens (U+00AD) survive into the output and break words ("contradi- ções").

## Not in the 1.3 line

- A local vision model for describing images: opt-in only, generated text labelled as generated, the default path stays
  model-free.
- The Office gaps listed in `CLAUDE.md`.
