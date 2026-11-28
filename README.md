# Kami

Kami is a reading aid for research papers and long articles. Give it a paper or a blog post and you get
the same text back with the parts that matter marked: the paper's main claims, the sentences its argument
leans on, the dense passages (with a plain-language restatement), and the definitions of new terms. Every
section also gets a label (study, read, skim or skip) and a difficulty, so you know where to spend time
before you start.

It runs locally as a small FastAPI app. The analysis uses whichever LLM provider you configure, and it
still works end to end with no key through a built-in offline demo analyzer.

![The reader: highlights drawn on the paper, a note on hover, and the reading plan on the right](docs/screenshots/reader.png)

<p>
  <img src="docs/screenshots/home.png" alt="Home page" width="62%">
  <img src="docs/screenshots/mobile.png" alt="The reader on a phone, with a note open as a bottom sheet" width="30%">
</p>

## What you can give it

- A PDF link, an arXiv link (`/abs/`, `/pdf/`, `/html/`, or a bare id such as `1706.03762`), or an
  OpenReview forum link. The PDF is always fetched.
- A blog post or article URL. The main text is extracted and shown in a clean reading column.
- An uploaded PDF, a photo or screenshot of a page (OCR), or a saved `.html` file. Drag and drop, use
  "choose a file", or paste an image.

## Highlight key

| Color | Type | What it marks | Note shown on hover or tap |
| --- | --- | --- | --- |
| Amber, underlined | Key claim | The 3 to 5 contributions or results the paper argues for | The claim in plain English, and what kind of evidence backs it |
| Yellow | Important | The one sentence that carries a section's central idea, design decision or result | Why it matters |
| Violet, underlined | Complex | A sentence a student is likely to misread: dense reasoning, a non-obvious "why", or a formula sentence | What it means, in simpler words |
| Teal, underlined | Definition | The sentence where a new term is introduced | A short definition |
| Labels by headings | Study / Read / Skim / Skip | The reading plan bucket and difficulty (1 to 5) for each section | Why it is in that bucket, and its prerequisites |

The legend chips above the reader turn each type on or off. Click a highlight to pin its note; on a phone
a tapped note opens as a bottom sheet. The side panel (a drawer under 1100px) holds the reading plan, the
list of main claims (click one to jump to it) and the prerequisites to learn first. Download exports the
paper as a PDF with the highlights burned in, or the notes as Markdown or plain text. Dark and light
themes follow the system setting and can be switched in the top bar.

Kami aims to mark little. Each section gets a highlight budget scaled to its length (1 to 4 items), no
more than 40% of a section is ever highlighted, and overlapping or repeated points are removed, so the
marks stay meaningful.

## How it works

```
 link / PDF / image / web page
            |
   app.py   fetch: arXiv and OpenReview links become PDF links, pages that declare a PDF get it
            |
   parse.py      PDFs: PyMuPDF words with exact boxes      article.py   web pages: trafilatura
   (or OCR)      images: RapidOCR boxes                                  (readability as fallback)
            \    heading detection -> sections            /  headings -> sections
             +------------------ one document model -----+
            |    words, tokens, sections
   signals.py    per-section stats: equation lines, new terms, citations, length
            |
   analyze.py    LLM 1  main claims, from abstract, intro and conclusion
                 LLM 2  one call per section: key points, complex arguments, definitions,
                        difficulty, prerequisites, self-check questions (within the section budget)
                 LLM 3  reading plan: every section bucketed study / read / skim / skip
            |
   spans.py      each quote is matched back to the exact words in the document
                 (exact, separator-free, ellipsis pieces, anchored, then fuzzy)
            |
   analyze.py    selection: trim or drop overlaps, drop near-duplicates, cap each section,
                 check that definitions contain their term, reject loose matches
            |
   JSON  ->  static/   pages as images with rectangles on top, or article text with <mark> spans
```

Every LLM answer is validated with Pydantic (`pipeline/schemas.py`). A malformed answer is retried once
with the validation error attached. If a section still fails, it is reported in a banner and the rest of
the paper carries on. If the reading-plan call fails, sections are bucketed from their own analysis
(claims backed, difficulty) and the panel says so.

Results are cached on disk per document (file hash, or extracted article text for web pages) and per
provider and model under `data/<id>/`, so reopening a paper is instant and costs nothing. The home page
lists recent documents from this cache.

## Setup

```bash
cd paper-highlighter
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env     # then add one provider key, see below
./run.sh 8770            # http://127.0.0.1:8770  (default port 8765)
```

No system packages are needed. OCR uses RapidOCR, whose ONNX models ship in the pip package. The fonts
(Newsreader, IBM Plex Sans and Mono, all SIL OFL) are bundled in `static/fonts`, so nothing loads from a
CDN.

## Providers and `.env`

`run.sh` loads `.env`. Set one key; the provider is picked from the first key found, or forced with
`LLM_PROVIDER`. `.env` is git-ignored; only `.env.example` is committed.

| LLM_PROVIDER | Key variable | Default model (override with `LLM_MODEL`) |
| --- | --- | --- |
| openai | OPENAI_API_KEY | gpt-4.1-mini |
| anthropic | ANTHROPIC_API_KEY | claude-haiku-4-5 |
| gemini | GEMINI_API_KEY | gemini-2.5-flash |
| xai | XAI_API_KEY | grok-3-mini |
| groq | GROQ_API_KEY | llama-3.3-70b-versatile |
| openrouter | OPENROUTER_API_KEY | google/gemini-2.5-flash |
| mock | none | offline heuristic demo |

Other settings:

- `LLM_BASE_URL` points any OpenAI-compatible provider at another server, for example a local Ollama
  (`LLM_PROVIDER=openai`, `OPENAI_API_KEY=ollama`, `LLM_BASE_URL=http://localhost:11434/v1`,
  `LLM_MODEL=qwen2.5:7b`).
- `LLM_MAX_TOKENS` caps each reply. The default is 1024 for paid models (OpenRouter reserves credit
  against it) and 6000 for free models, which are often reasoning models that need room to think.
- On OpenRouter, a model that is out of credits, rate limited or returns an empty or cut-off reply is
  skipped for the next one: `LLM_MODELS` (comma-separated), then a built-in list of cheap models, then
  free models. A key that has never bought credits skips straight to the free models. Free models are
  limited to about 50 requests a day per key, which is roughly two papers.
- Provider errors are shown as one plain sentence (rate limit, no credits, rejected key) rather than the
  raw response.

With no key the app runs the offline demo analyzer (`pipeline/mock_llm.py`). It picks real sentences by
keyword and math-density heuristics, so highlights render correctly, but the notes are placeholders and
the UI says so. `GET /api/config` reports the active provider, never the key.

A typical paper takes 20 to 30 LLM calls (1 for claims, 1 per section, 1 for the plan), 4 at a time.

## Running and tests

```bash
./run.sh 8770                                   # start the server
.venv/bin/pytest -q                             # 36 tests, no network and no API key needed
.venv/bin/python tests/screenshot.py            # UI check with the server running (see below)
```

The pytest suite covers PDF and image parsing (including OCR headings), quote matching, highlight
selection (overlap, duplicates, density cap, definition checks), the pipeline with the mock analyzer,
retries and provider fallback, web article extraction and paywall rejection, link rewriting, and the HTTP
API end to end.

`tests/screenshot.py` drives a headless Chrome (system Chrome, or run
`.venv/bin/python -m playwright install chromium` once) through the home page, the reader, a hover note,
dark mode, an article, the loading and error states, and a 390px phone layout with the drawer. It only
opens documents already in the cache, so it makes no LLM calls. It fails on page errors or if the legend
controls overlap. Images go to `.shots/`.

### Measuring highlight quality

`tools/eval_highlights.py` runs the full pipeline on a paper and prints metrics: highlight count by type,
quote match rate, spans dropped in selection, overlapping and near-duplicate pairs, share of the body
highlighted, and failed sections. Every LLM reply is cached in `.eval_cache/` keyed by the exact prompt,
so re-running costs nothing unless a prompt changes, and `--offline` never calls the provider.

```bash
set -a; . ./.env; set +a
.venv/bin/python tools/eval_highlights.py --label after            # samples/attention.pdf by default
.venv/bin/python tools/eval_highlights.py --label after --offline  # replay from the cache only
```

On the bundled Attention paper, with the same free model before and after the current prompts and
selection rules:

| Metric | Before | After |
| --- | --- | --- |
| Highlights | 99 | 44 |
| Share of body text highlighted | 51% | 24% |
| Highlights per 1,000 words | 22.6 | 10.0 |
| Quote match rate | 100% | 100% |
| Matched quotes dropped as overlaps | 19 | 0 |
| Spans longer than 45 words | 1 | 0 |

## API

| Method | Path | Purpose |
| --- | --- | --- |
| POST | /api/analyze | form field `url` (PDF, arXiv or web page) or `file` (PDF, image, .html); `force=true` ignores the cache. Returns `{doc_id, kind}` |
| POST | /api/sample/attention | analyze the bundled sample paper |
| GET | /api/recent | recently analyzed documents from the cache |
| GET | /api/status/{doc_id} | `{status: running / done / error, stage, progress}` |
| GET | /api/doc/{doc_id} | the full analysis JSON |
| GET | /api/doc/{doc_id}/page/{n}.png | a rendered page image (PDF and image input) |
| GET | /api/doc/{doc_id}/export?fmt=pdf\|md\|txt | highlighted PDF, or the notes as Markdown or text |
| GET | /api/config | active provider and which key names are present |

The page also accepts `/?url=<link>` to start right away and `/?doc=<doc_id>` to reopen a result.

## Project layout

```
app.py                 FastAPI app: input handling, jobs, cache, page rendering, export, static files
pipeline/parse.py      PDF and image parsing into words, tokens and sections
pipeline/article.py    web article extraction into the same document model
pipeline/signals.py    per-section signals
pipeline/analyze.py    the pipeline, section budgets and highlight selection
pipeline/spans.py      quote to word range to page rectangle matching
pipeline/llm.py        provider clients, OpenRouter fallback, readable errors
pipeline/mock_llm.py   offline analyzer used when no key is set
pipeline/schemas.py    Pydantic models for every LLM answer
pipeline/export.py     highlighted PDF, Markdown and text export
prompts/               claims, section and plan prompts
static/                index.html, app.js, style.css, fonts
samples/attention.pdf  the paper behind the home page example
tests/                 pytest suite, fixtures, screenshot script
tools/                 highlight quality evaluation
docs/screenshots/      images used in this README
```

## Limitations

- Scanned PDFs with no text layer are rejected; upload page images instead. OCR reads one image at a
  time.
- Heading detection relies on bold or larger numbered headings. Unusual layouts can come out as fewer,
  larger sections; the analysis still works, the plan is just coarser.
- Footnotes and page footers are left out of the analysis on purpose. Text inside figures and most math
  is not highlighted; equations only count as a signal.
- On PDFs the highlights are drawn over page images, so text in the reader is not selectable (article
  text is).
- Highlight quality depends on the model. Small free models follow the quote rules less reliably; quotes
  that cannot be matched to the text are dropped rather than guessed.
- Some sites refuse automated requests (Medium, Cloudflare challenges, hard paywalls), and pages built
  entirely with JavaScript have no text to extract. Save the page as PDF and upload it.
- Jobs live in memory. If the server restarts mid-analysis, submit again; finished results stay cached.
