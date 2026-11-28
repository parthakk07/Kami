"""End-to-end tests. Run: .venv/bin/pytest -q tests"""
import asyncio
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pymupdf
import pytest

from pipeline import analyze
from pipeline.llm import FallbackLLM, LLMError, OpenAICompatLLM
from pipeline.mock_llm import MockLLM
from pipeline.parse import parse_image, parse_pdf
from pipeline.schemas import ClaimsOut
from pipeline.spans import SpanIndex

PDF = Path(__file__).parent / "attention.pdf"


@pytest.fixture(scope="module")
def doc():
    return parse_pdf(PDF.read_bytes())


def test_sections(doc):
    titles = [s.title for s in doc.sections]
    assert doc.title == "Attention Is All You Need"
    for t in ["Abstract", "1 Introduction", "3.2.1 Scaled Dot-Product Attention", "7 Conclusion", "References"]:
        assert t in titles


def test_span_exact_and_fuzzy(doc):
    idx = SpanIndex(doc)
    q = "We propose a new simple network architecture, the Transformer, based solely on attention mechanisms"
    a, b, conf = idx.find(q)
    assert conf == 1.0 and doc.text(a, b).startswith("We propose")
    # paraphrased edges and a dropped word still land on the same place
    q2 = "we propose a new network architecture, the Transformer, based solely on attention mechanisms, dispensing with recurrence"
    a2, b2, conf2 = idx.find(q2)
    assert abs(a2 - a) <= 1 and conf2 >= 0.6
    assert idx.rects(a, b)[0]["page"] == 0


def test_full_pipeline_mock(doc):
    r = asyncio.run(analyze.run(doc, MockLLM()))
    assert r["claims"] and r["highlights"]
    assert r["stats"]["unmatched_quotes"] == 0
    assert {o["bucket"] for o in r["plan"]["order"]} <= {"study", "read", "skim", "skip"}
    for h in r["highlights"]:
        assert h["rects"] and all(x["x1"] > x["x0"] for x in h["rects"])


def test_pipeline_emits_partial_updates(doc):
    snaps = []

    async def on_update(result):
        snaps.append(result)

    r = asyncio.run(analyze.run(doc, MockLLM(), on_update=on_update))
    assert len(snaps) >= 3
    assert snaps[0].get("partial") is True
    assert "partial" not in r
    assert any(s["highlights"] and s is not snaps[0] for s in snaps)


class FlakyLLM(MockLLM):
    """Returns garbage on the first call of each kind, then valid JSON."""
    def __init__(self):
        self.seen = set()
    async def complete(self, prompt, kind, ctx):
        if kind not in self.seen:
            self.seen.add(kind)
            return "Sure! Here is the answer: {not json"
        return await super().complete(prompt, kind, ctx)


def test_retry_once_on_bad_json(doc):
    llm = FlakyLLM()
    out = asyncio.run(analyze.call_validated(llm, "x", "claims", {"text": doc.section_text(doc.sections[1])}, ClaimsOut))
    assert out.claims


def test_openai_compatible_provider(doc):
    """Drive the real HTTP client against a local fake OpenAI-compatible server."""
    mock = MockLLM()

    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            assert self.headers["Authorization"] == "Bearer test-key"
            assert body["max_tokens"] == 1024
            prompt = body["messages"][-1]["content"]
            # answer in a markdown fence to exercise JSON extraction
            content = "```json\n" + json.dumps({"claims": [{"id": "C1", "claim": "Transformers use only attention.",
                       "quote": "We propose a new simple network architecture, the Transformer, based solely on attention mechanisms, dispensing with recurrence and convolutions entirely.",
                       "evidence_hint": "experiment"}]}) + "\n```" if "main claims" in prompt else "{}"
            data = json.dumps({"choices": [{"message": {"content": content}}]}).encode()
            self.send_response(200); self.send_header("Content-Type", "application/json"); self.end_headers(); self.wfile.write(data)
        def log_message(self, *a): pass

    srv = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    llm = OpenAICompatLLM("openai", "test-key", f"http://127.0.0.1:{srv.server_port}", "fake")
    out = asyncio.run(analyze.call_validated(llm, analyze.render("claims", text="..."), "claims", {}, ClaimsOut))
    srv.shutdown()
    assert out.claims[0].id == "C1"


class _StubLLM:
    name = "openrouter"
    is_mock = False

    def __init__(self, model, reply):
        self.model = model
        self._reply = reply
        self.calls = 0

    async def complete(self, prompt, kind, ctx):
        self.calls += 1
        if isinstance(self._reply, Exception):
            raise self._reply
        return self._reply


def test_fallback_skips_paid_after_never_purchased():
    paid = _StubLLM("google/gemini-2.5-flash", LLMError(
        'openrouter HTTP 402: {"error":{"message":"Insufficient credits. This account never purchased credits."}}'))
    paid2 = _StubLLM("openai/gpt-4o-mini", LLMError("openrouter HTTP 500: should not be called"))
    free = _StubLLM("openrouter/free", '{"ok": true}')
    llm = FallbackLLM([paid, paid2, free])
    out = asyncio.run(llm.complete("x", "claims", {}))
    assert out == '{"ok": true}'
    assert paid.calls == 1 and paid2.calls == 0 and free.calls == 1
    assert llm.model == "openrouter/free"


def test_fallback_skips_empty_then_sticky():
    empty = _StubLLM("openrouter/free", LLMError("openrouter empty response from openrouter/free"))
    good = _StubLLM("baidu/ernie-5.5-flash-preview:free", '{"ok": true}')
    llm = FallbackLLM([empty, good])
    out = asyncio.run(llm.complete("x", "claims", {}))
    assert out == '{"ok": true}' and empty.calls == 1 and good.calls == 1
    assert llm._clients[0] is good
    asyncio.run(llm.complete("y", "claims", {}))
    assert good.calls == 2 and empty.calls == 1


def test_image_input(tmp_path):
    pdf = pymupdf.open(PDF)
    png = pdf[2].get_pixmap(matrix=pymupdf.Matrix(2, 2)).tobytes("png")
    d = parse_image(png)
    assert len(d.tokens) > 200
    assert any("Encoder and Decoder" in s.title for s in d.sections)
    r = asyncio.run(analyze.run(d, MockLLM()))
    assert r["highlights"] and r["pages"][0]["width"] == pdf[2].rect.width * 2


def test_ocr_respace_glued_headings():
    from pipeline.parse import _respace_ocr

    vocab = {"encoder", "decoder", "stacks", "and", "attention", "scaled", "head"}
    assert _respace_ocr("3.1EncoderandDecoderStacks", vocab) == "3.1 Encoder and Decoder Stacks"
    assert _respace_ocr("3.2.2Multi-HeadAttention", vocab) == "3.2.2 Multi-Head Attention"
    assert _respace_ocr("Encoder:The encoder is", vocab) == "Encoder: The encoder is"
    # CamelCase names in body text and figure labels stay intact
    assert _respace_ocr("MatMul", vocab) == "MatMul"
    assert _respace_ocr("LayerNorm(x + Sublayer(x))", vocab) == "LayerNorm(x + Sublayer(x))"


def test_fallback_skips_truncated_reply():
    cut = _StubLLM("openrouter/free", LLMError("openrouter truncated response from openrouter/free (max_tokens=6000)"))
    good = _StubLLM("baidu/ernie-5.5-flash-preview:free", '{"ok": true}')
    llm = FallbackLLM([cut, good])
    assert asyncio.run(llm.complete("x", "claims", {})) == '{"ok": true}'
    assert cut.calls == 1 and good.calls == 1


# --- highlight selection and quote matching -------------------------------------------------

def test_flat_match_handles_glued_and_split_words(doc):
    from pipeline.spans import SpanIndex

    idx = SpanIndex(doc)
    # the PDF text has "thequery" glued; the model writes it correctly
    hit = idx.find("We compute the dot products of the query with all keys, divide each by")
    assert hit and hit[2] == 1.0
    # "self attention" written without the hyphen still matches exactly
    hit = idx.find("Self attention, sometimes called intra attention is an attention mechanism relating different positions")
    assert hit and hit[2] == 1.0


def test_ellipsis_quote_matches_both_parts(doc):
    from pipeline.spans import SpanIndex

    idx = SpanIndex(doc)
    hit = idx.find("We propose a new simple network architecture, the Transformer ... dispensing with recurrence and convolutions entirely.")
    full = idx.find("We propose a new simple network architecture, the Transformer, based solely on attention mechanisms, "
                    "dispensing with recurrence and convolutions entirely.")
    assert hit and full and hit[:2] == full[:2]


def test_section_budget_scales_with_length():
    assert analyze.section_budget(30) == 1
    assert analyze.section_budget(200) == 2
    assert analyze.section_budget(5000) == 4


def test_trim_keeps_free_part_or_drops():
    assert analyze._trim(0, 30, []) == (0, 30)
    assert analyze._trim(0, 30, [(0, 3)]) == (3, 30)  # small overlap: trimmed
    assert analyze._trim(0, 30, [(5, 25)]) is None  # mostly covered: dropped


def _sec(doc, word):
    return next(s for s in doc.sections if word in s.title)


def test_highlights_dedupe_overlap_neardup_and_bad_definitions(doc):
    from pipeline.spans import SpanIndex

    idx = SpanIndex(doc)
    s = _sec(doc, "Scaled Dot-Product")
    q = "We compute the dot products of the query with all keys, divide each by"
    analyses = {s.id: {
        "key_points": [{"quote": q, "note": "n1"}],
        "complex_arguments": [{"original": q + " and apply a softmax function", "plain": "p"}],
        "definitions": [
            {"term": "Scaled Dot-Product Attention", "quote": 'We call our particular attention "Scaled Dot-Product Attention"', "plain": "d"},
            {"term": "softmax temperature", "quote": 'We call our particular attention "Scaled Dot-Product Attention"', "plain": "x"},
        ],
    }}
    hs, unmatched, n = analyze._highlights(doc, idx, [], analyses)
    types = sorted(h["type"] for h in hs)
    # the key point repeats the complex argument and is dropped; the definition whose term is not
    # in its quote is dropped; nothing overlaps
    assert types == ["complex", "definition"]
    rs = sorted(tuple(h["token_range"]) for h in hs)
    assert all(b <= c for (a, b), (c, d) in zip(rs, rs[1:]))
    assert hs[[h["type"] for h in hs].index("definition")]["term"] == "Scaled Dot-Product Attention"


def test_section_density_cap(doc):
    from pipeline.spans import SpanIndex

    idx = SpanIndex(doc)
    s = _sec(doc, "Hardware")
    sents = [x.strip() for x in doc.section_text(s).split(". ") if len(x.split()) >= 6]
    analyses = {s.id: {"key_points": [{"quote": x, "note": "n"} for x in sents], "complex_arguments": [], "definitions": []}}
    hs, _, _ = analyze._highlights(doc, idx, [], analyses)
    covered = sum(h["token_range"][1] - h["token_range"][0] for h in hs)
    assert hs and covered <= analyze.MAX_SECTION_SHARE * (s.end - s.start)


def test_fallback_plan_item_uses_section_analysis():
    hard = analyze.fallback_plan_item("S3", {"difficulty": 4, "supports_claims": ["C1"], "difficulty_reason": "x"})
    easy = analyze.fallback_plan_item("S4", {"difficulty": 2, "supports_claims": [], "difficulty_reason": "x"})
    assert hard["bucket"] == "study" and "C1" in hard["why"]
    assert easy["bucket"] == "skim" and "2 of 5" in easy["why"]


def test_friendly_error_messages():
    from pipeline.llm import friendly_error

    assert "daily limit" in friendly_error('openrouter HTTP 429: {"error":{"message":"Rate limit exceeded: free-models-per-day."}}')
    assert "out of credits" in friendly_error('openrouter HTTP 402: {"error":{"message":"Insufficient credits"}}')
    assert "rejected" in friendly_error("openai HTTP 401: bad key")
