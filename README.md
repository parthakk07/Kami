<!--
Kami is an open-source AI reading assistant for research papers and long articles. It takes a PDF, an
arXiv or OpenReview link, a photo or screenshot of a page, or a blog post URL, and shows the text itself
with the key claims, important sentences, complex arguments (restated in plain English) and definitions
highlighted, plus a study / read / skim / skip reading plan with a difficulty for every section. It is a
self-hosted FastAPI app that works with OpenAI, Anthropic, Gemini, xAI, Groq, OpenRouter, Ollama or any
OpenAI-compatible LLM, and runs offline in a demo mode with no API key. Keywords: paper highlighter,
research paper summarizer, arXiv reader, PDF annotation, academic reading tool, LLM study aid.
-->

<p align="center">
  <img src="assets/readme/hero.svg" width="100%" alt="Animated banner: on the left the Kami wordmark and the line 'Read papers like someone already highlighted them.' On the right a paper page fills with grey text lines, then an amber highlight sweeps across a key claim, a yellow one across an important sentence, a violet one across a complex argument while a note card fades in with a plain-English restatement, and a teal one across a definition. Finally STUDY, READ, SKIM and SKIP labels stamp into the margin beside each section.">
</p>

<h1 align="center">Kami</h1>

<p align="center"><b>Give it a paper or an article. Get the same text back with the parts that matter already marked.</b></p>

<p align="center">
  <a href="#see-it-in-action">Demo</a> ·
  <a href="#install">Install</a> ·
  <a href="#how-it-works">How it works</a> ·
  <a href="#highlight-colour-key">Highlights</a> ·
  <a href="#providers">Providers</a> ·
  <a href="#faq">FAQ</a>
</p>

<p align="center">
  <img alt="Python 3.12" src="https://img.shields.io/badge/python-3.12-3776ab">
  <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-backend-009688">
  <img alt="Tests: 36 passing" src="https://img.shields.io/badge/tests-36%20passing-3c6a4e">
  <img alt="Works offline in demo mode" src="https://img.shields.io/badge/works%20offline-demo%20mode-8b867c">
</p>

**Kami is a local web app that reads a research paper or a long article with an LLM and draws highlights
on the original text, so you can see the claims, the hard parts and the new terms before you read a line.**

- **Highlights on the real page.** PDFs are shown as page images with the marks drawn on the exact words;
  web articles are shown as clean text with the marks inline.
- **Notes in plain English.** Hover or tap a highlight to see why it matters, what a dense sentence means,
  or what a new term is.
- **A reading plan.** Every section gets a STUDY, READ, SKIM or SKIP label and a difficulty from 1 to 5,
  with prerequisites and self-check questions in the side panel.
- **Few, precise marks.** Each section has a highlight budget based on its length, and overlapping or
  repeated points are removed, so about a quarter of a paper ends up marked, not half.
- **Your choice of model.** Six hosted providers, Ollama or any OpenAI-compatible server, or no key at all
  with the offline demo analyzer. Results are cached on disk, so reopening a paper is free.

## See it in action

<p align="center">
  <img src="assets/readme/demo.gif" width="100%" alt="Demo: the arXiv link 1706.03762 is pasted on the home page and submitted, the loading screen steps through the pipeline stages, the paper opens with highlights, a violet highlight is hovered to show its plain-English note, and a section in the reading plan is opened to show its prerequisites.">
</p>

<table>
  <tr>
    <td width="68%"><img src="docs/screenshots/reader.png" alt="The reader on a laptop: highlighted paper page, a hover note on a complex argument, and the reading plan panel"></td>
    <td width="32%"><img src="docs/screenshots/mobile.png" alt="The reader on a phone, with a tapped note open as a bottom sheet"></td>
  </tr>
  <tr>
    <td align="center">Reader with a hover note and the reading plan</td>
    <td align="center">On a phone, a tapped note opens as a sheet</td>
  </tr>
</table>

The demo GIF is recorded from the running app on a cached result (`tests/record_demo.py`); it makes no
LLM calls.

## Highlight colour key

| Colour | Meaning | Note shown on hover or tap |
| --- | --- | --- |
| Amber, underlined | **Key claim**: one of the 3 to 5 contributions or results the paper argues for | The claim in plain English, and what kind of evidence backs it |
| Yellow | **Important**: the sentence that carries a section's central idea, design decision or result | Why it matters |
| Violet, underlined | **Complex argument**: dense reasoning, a non-obvious "why", or a sentence built around a formula | What it means, in simpler words |
| Teal, underlined | **Definition**: the sentence where a new term is introduced | A short definition |
| Label by each heading | **STUDY / READ / SKIM / SKIP** and a difficulty D1 to D5 | Why the section is in that bucket, and what to know first |

The legend chips above the reader turn each type on or off. Click a highlight to pin its note. Download
exports the paper as a PDF with the highlights on the page, or the notes as Markdown or plain text. The
app has a light and a dark theme.

## Install

Python 3.12 and no system packages (OCR uses RapidOCR, which ships in the pip package).

```bash
git clone https://github.com/parthakk07/Kami.git && cd Kami
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env && ./run.sh 8770        # open http://127.0.0.1:8770
```

`run.sh` loads `.env` and defaults to port 8765 when no port is given. With an empty `.env` the app runs
the offline demo analyzer; add one provider key for real analysis. `.env` is git-ignored.

### Providers

Set one key. The provider is picked from the first key found, or forced with `LLM_PROVIDER`. `LLM_MODEL`
overrides the default model.

<details>
<summary><b>OpenAI</b> (default model gpt-4.1-mini)</summary>

```env
LLM_PROVIDER=openai
OPENAI_API_KEY=sk-...
```
</details>

<details>
<summary><b>Anthropic</b> (default model claude-haiku-4-5)</summary>

```env
LLM_PROVIDER=anthropic
ANTHROPIC_API_KEY=sk-ant-...
```
</details>

<details>
<summary><b>Google Gemini</b> (default model gemini-2.5-flash)</summary>

```env
LLM_PROVIDER=gemini
GEMINI_API_KEY=...
```
</details>

<details>
<summary><b>xAI</b> (default model grok-3-mini)</summary>

```env
LLM_PROVIDER=xai
XAI_API_KEY=...
```
</details>

<details>
<summary><b>Groq</b> (default model llama-3.3-70b-versatile)</summary>

```env
LLM_PROVIDER=groq
GROQ_API_KEY=...
```
</details>

<details>
<summary><b>OpenRouter</b> (default model google/gemini-2.5-flash, with fallbacks)</summary>

```env
LLM_PROVIDER=openrouter
OPENROUTER_API_KEY=sk-or-...
# optional extra models to try, in order
LLM_MODELS=google/gemini-2.5-flash,openai/gpt-4o-mini
```

If a model is out of credits, rate limited, or returns an empty or cut-off reply, Kami moves to the next
one: `LLM_MODELS`, then a built-in list of cheap models, then free models. A key that has never bought
credits goes straight to the free models, which OpenRouter limits to a small number of requests per day.
</details>

<details>
<summary><b>Ollama or any OpenAI-compatible server</b></summary>

```env
LLM_PROVIDER=openai
OPENAI_API_KEY=ollama
LLM_BASE_URL=http://localhost:11434/v1
LLM_MODEL=qwen2.5:7b
```

`LLM_BASE_URL` works the same way for vLLM, LM Studio or any server that speaks the OpenAI chat API.
</details>

<details>
<summary><b>No key: offline demo mode</b></summary>

With no key (or `LLM_PROVIDER=mock`) the built-in analyzer picks real sentences by keyword and
math-density heuristics. Highlights render correctly but the notes are placeholders, and the app shows a
banner saying so.
</details>

`LLM_MAX_TOKENS` caps each reply: 1024 by default for paid models, 6000 for free models, which are often
reasoning models that need room. `GET /api/config` reports the active provider, never the key.

## How it works

<p align="center">
  <img src="assets/readme/how-it-works.svg" width="100%" alt="Pipeline diagram: a dot travels through six stages, lighting each one in turn: input, parse with PyMuPDF or OCR, signals, LLM passes for claims, sections and the plan, span matching, and the reader.">
</p>

1. **Input.** A PDF, an arXiv or OpenReview link (rewritten to its PDF), an image, or a web page.
2. **Parse.** PyMuPDF gives every word with its exact box; images go through RapidOCR. Web pages are
   extracted with trafilatura (readability-lxml as a fallback). Headings become sections.
3. **Signals.** Cheap counts per section: equation lines, newly defined terms, citations, length.
4. **LLM passes.** One call finds the main claims from the abstract, introduction and conclusion. One
   call per section returns key points, complex arguments with a plain restatement, definitions,
   difficulty, prerequisites and self-check questions, within that section's highlight budget. A last
   call builds the reading plan. Every answer is validated and retried once if malformed.
5. **Spans.** Each quote is matched back to the exact words: exact match, then ignoring spaces and
   hyphens, then ellipsis pieces, then anchored and fuzzy match. Overlaps are trimmed, repeats dropped,
   no section is more than 40% highlighted, and definitions must contain their term.
6. **Reader.** Page images with rectangles drawn on top, or article text with `<mark>` spans, plus the
   reading plan panel.

A typical paper takes 20 to 30 LLM calls, 4 at a time. Results are cached under `data/` per document
and per provider and model.

## Quality

Measured on the bundled paper *Attention Is All You Need* with `tools/eval_highlights.py`. All three
columns score the same cached model answers (a free OpenRouter model), so the only thing that changes is
Kami's code.

| Metric | Original prompts and selection | Original answers, current selection | Current prompts and selection |
| --- | --- | --- | --- |
| Highlights | 99 | 75 | 44 |
| Share of body text highlighted | 51% | 38% | 24% |
| Highlights per 1,000 words | 22.6 | 17.1 | 10.0 |
| Quotes matched to the text | 100% | 100% | 100% |
| Spans longer than 45 words | 1 | 0 | 0 |
| Definitions that contain their term | 9 of 10 | 4 of 4 | 3 of 3 |

To reproduce (every LLM reply is cached in `.eval_cache/`, keyed by the exact prompt):

```bash
set -a; . ./.env; set +a
.venv/bin/python tools/eval_highlights.py --label run1            # full pipeline, calls the model once
.venv/bin/python tools/eval_highlights.py --label run1 --offline  # replay from the cache only
.venv/bin/python tools/eval_highlights.py --rescore run1          # current selection code, no calls
```

## Limitations

- OCR runs on images only. A scanned PDF with no text layer yields little or no text; upload the pages as
  images instead, one image at a time.
- Heading detection relies on bold or larger numbered headings. Unusual layouts can come out as fewer,
  larger sections.
- Footnotes and page footers are skipped on purpose. Text inside figures and most math is not
  highlighted; equations only count as a signal.
- On PDFs the highlights sit over page images, so text in the reader is not selectable (article text is).
- Quality depends on the model. Small free models follow the quote rules less reliably; quotes that cannot
  be matched are dropped, not guessed.
- Some sites block automated requests (Medium, Cloudflare challenges, hard paywalls), and pages built
  entirely with JavaScript have no text to extract. Save the page as PDF and upload it.
- Jobs live in memory. If the server restarts mid-analysis, submit again; finished results stay cached.

## FAQ

<details>
<summary><b>Does my paper leave my machine?</b></summary>

The app runs locally. The text of each section is sent to the LLM provider you configure. With Ollama or
another local server, or in demo mode, nothing leaves your machine except fetching the link you paste.
</details>

<details>
<summary><b>How much does a paper cost?</b></summary>

About 20 to 30 LLM calls: one for the claims, one per section and one for the plan. With a small model
such as gemini-2.5-flash or gpt-4.1-mini that is usually a few cents. Reopening a paper reads the cache
and costs nothing.
</details>

<details>
<summary><b>Can I use it without an API key?</b></summary>

Yes. The demo analyzer runs offline and shows how the reader works, but its notes are placeholders. For
real notes, use a free or local model through OpenRouter or Ollama.
</details>

<details>
<summary><b>Why are some sentences I care about not highlighted?</b></summary>

Kami marks little on purpose: each section gets 1 to 4 highlights depending on its length, and at most 40%
of a section is marked. The full section analysis, prerequisites and self-check questions are in the
reading plan panel.
</details>

<details>
<summary><b>Does it work on blog posts and photos of pages?</b></summary>

Yes. Web articles are extracted into a clean reading column with the same highlights. A photo or
screenshot of a page goes through OCR. You can drag and drop a file or paste an image anywhere on the home
page.
</details>

<details>
<summary><b>Can I export the highlights?</b></summary>

Yes. Download gives a PDF of the paper with the highlights on the page, or the notes as Markdown or plain
text.
</details>

## Contributing

Issues and pull requests are welcome. Before opening a pull request:

```bash
.venv/bin/pytest -q                        # no network or API key needed
.venv/bin/python tests/screenshot.py       # with the server running; cached documents only
```

If you change a prompt or the highlight selection, include `tools/eval_highlights.py` numbers from before
and after. Keep the interface plain: thin lines, no heavy animation, no emojis.

## License

No license file has been added yet, so the default applies: the code is public to read, but all rights
are reserved by the author until a license is chosen. The bundled Newsreader and IBM Plex fonts are under
the SIL Open Font License (`static/fonts/LICENSE.txt`).
