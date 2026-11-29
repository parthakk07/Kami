# Prompt: build a showcase README for Kami

Paste this into a coding agent (Cursor, Claude Code, Codex) opened at the repo root.

---

You are redesigning `README.md` for **Kami**, an open-source tool that takes a research paper (PDF, arXiv link, image) or a web article and shows the text itself with the important parts highlighted: amber for key claims, yellow for important sentences, violet for complex arguments (restated simply), teal for definitions, plus STUDY / READ / SKIM / SKIP labels and a D1-D5 difficulty on every section. Read the current `README.md`, `app.py`, `pipeline/` and `static/` first, and keep every technical fact accurate. Never invent features, numbers, stars or users.

## Goal
A README that looks like a product landing page on GitHub, in the style of github.com/AgriciDaniel/claude-blog: animated SVG banners, a centered header, badges, demo GIFs, answer-first copy, and collapsible detail. It should be clean and minimal, with thin lines, plenty of whitespace and no emojis.

## Deliverables
1. `assets/readme/hero.svg` (1200x420), a self-contained animated SVG:
   - A paper page is drawn with grey text lines. Then highlights sweep across specific lines one by one, left to right: amber, yellow, violet and teal.
   - A small note card fades in next to the violet line with a plain-English restatement.
   - Section labels STUDY / READ / SKIM / SKIP stamp in the margin.
   - The "Kami" wordmark sits on the left with the tagline "Read papers like someone already highlighted them."
   - Use only inline `<style>` with `@keyframes`, with no JavaScript, external fonts or images, because GitHub strips scripts.
   - Use system font stacks. The loop runs about 8s, then holds and restarts.
   - Support light and dark through `@media (prefers-color-scheme: dark)` inside the SVG.
   - Keep the file under 40 KB.
2. `assets/readme/how-it-works.svg` (1200x360), an animated pipeline:
   - Stages: input, parse (PyMuPDF / OCR), signals, LLM passes (claims, sections, plan), spans, reader.
   - A dot travels through the stages, and each stage lights up as the dot passes it.
3. A demo GIF at `assets/readme/demo.gif`, at most 8 MB and 1200px wide:
   - It shows the home page, pasting the arXiv link 1706.03762, the loading stages, the highlighted reader, a hover note, and the Reading plan panel.
   - Record it with the existing Playwright setup in `tests/screenshot.py`, using cached data only and no LLM calls, then convert the frames with ffmpeg.
4. A rewritten `README.md`:
   - A hidden HTML comment at the top with a keyword-rich one-paragraph description, for search.
   - `<img>` for the hero, with a descriptive alt text that narrates the animation.
   - A centered `<h1>Kami</h1>`, then a bold one-line pitch and a row of anchor links: Demo · Install · How it works · Highlights · Providers · FAQ.
   - A centered badge row from shields.io: license, Python 3.12, FastAPI, tests passing, and "works offline (demo mode)". Use only badges that are true.
   - One bold sentence that says what Kami is, then 5 "what you get" bullets, each with a bold lead.
   - "See it in action" with the GIF and 2 or 3 screenshots from `docs/screenshots/`, side by side in an HTML table.
   - A highlight colour key table showing the colour, its meaning and the note shown on hover.
   - "Install" in 3 commands, with all six providers inside `<details>` blocks (OpenAI, Anthropic, Gemini, xAI, Groq, OpenRouter, plus Ollama / any OpenAI-compatible server) and the `.env` keys.
   - "How it works" with the pipeline SVG, followed by a short numbered explanation.
   - "Quality" showing the measured numbers from `tools/eval_highlights.py` (re-run it, don't copy old numbers), plus how to reproduce them.
   - "Limitations" in honest bullets.
   - An FAQ of 5 or 6 questions inside `<details>`.
   - "Contributing" and the license.
   - No author bio and no deploy section.

## Writing rules
- Answer first: say what it does before how to install it.
- Use plain words and short sentences, with no hype words such as "revolutionary", "blazing" or "seamless".
- Don't use emojis or exclamation marks.
- Every claim must be true of the current code.

## Check before finishing
- Open each SVG in a browser in light and dark mode and confirm the animation plays and nothing overflows.
- Preview the README with `grip` or a GitHub preview and confirm every image path and anchor link works.
- Confirm the SVG files contain no `<script>` and stay under the size limits, and the GIF stays under 8 MB.
- Commit the assets and the README separately, with clear messages.
