"""The analysis pipeline: signals, claims, per-section analysis, reading plan, highlight spans."""
from __future__ import annotations

import asyncio
import json
import logging
from pathlib import Path
from typing import Awaitable, Callable

from pydantic import BaseModel, ValidationError

from . import signals as sig
from .llm import BaseLLM, LLMError, extract_json
from .parse import Document, Section
from .schemas import ClaimsOut, ReadingPlan, SectionAnalysis
from .spans import SpanIndex, norm

log = logging.getLogger("paper.analyze")
PROMPTS = Path(__file__).resolve().parent.parent / "prompts"
MAX_SECTION_CHARS = 14000
MIN_SECTION_TOKENS = 40
CONCURRENCY = 4
PRIORITY = {"claim": 0, "complex": 1, "key": 2, "definition": 3}
MAX_SECTION_SHARE = 0.4  # at most this share of a section's words gets highlighted (claims exempt)
NEAR_DUP = 0.5  # content-word Jaccard above which two quotes count as the same point
MIN_TRIM_TOKENS = 8
_STOP = set("a an the of to in on for and or is are be by with as that this it its we our from at which can "
            "these those has have was were".split())

Progress = Callable[[str, float], Awaitable[None] | None]
Update = Callable[[dict], Awaitable[None] | None]


def render(name: str, **kw) -> str:
    t = (PROMPTS / f"{name}.txt").read_text()
    for k, v in kw.items():
        t = t.replace("{{" + k + "}}", str(v))
    return t


async def call_validated(llm: BaseLLM, prompt: str, kind: str, ctx: dict, model: type[BaseModel]) -> BaseModel:
    """Ask, parse, validate. On a bad answer retry once with the error attached."""
    last_err = None
    for attempt in range(2):
        p = prompt if attempt == 0 else (
            prompt + f"\n\nYour previous answer was invalid ({last_err}). Return only one valid JSON object matching the format exactly.")
        raw = await llm.complete(p, kind, ctx)
        try:
            return model.model_validate(extract_json(raw))
        except (json.JSONDecodeError, ValidationError, ValueError) as e:
            last_err = str(e).splitlines()[0][:200]
            log.warning("invalid %s output (attempt %d): %s", kind, attempt + 1, last_err)
    raise LLMError(f"{kind}: model returned invalid JSON twice ({last_err})")


def _claims_text(doc: Document) -> str:
    parts = []
    for s in doc.sections:
        t = s.title.lower()
        if any(k in t for k in ("abstract", "introduction", "conclusion", "opening", "summary", "takeaway",
                                "final thoughts", "tl;dr", "tldr")):
            parts.append(doc.section_text(s))
    if sum(len(p) for p in parts) < 1500:  # no abstract-like sections (blog posts, single pages)
        parts = [doc.text(0, min(len(doc.tokens), 1800))]
    text = "\n\n".join(parts)
    return text[:16000]


async def _maybe(cb, *args):
    if cb:
        r = cb(*args)
        if asyncio.iscoroutine(r):
            await r


def section_budget(n_words: int) -> int:
    """How many highlights (key + complex + definition) a section of this length can carry."""
    return max(1, min(4, round(n_words / 90)))


def _content_words(text: str) -> set[str]:
    out = set()
    for w in text.split():
        k = norm(w)
        if len(k) > 2 and k not in _STOP:
            out.add(k[:-1] if k.endswith("s") and len(k) > 4 else k)
    return out


def _jaccard(a: set, b: set) -> float:
    return len(a & b) / len(a | b) if a and b else 0.0


def _trim(a: int, b: int, taken: list[tuple[int, int]]) -> tuple[int, int] | None:
    """Cut the parts of [a, b) already highlighted; keep the larger free piece if it is still substantial."""
    free = [(a, b)]
    for ta, tb in taken:
        nxt = []
        for x, y in free:
            if tb <= x or ta >= y:
                nxt.append((x, y))
                continue
            if ta > x:
                nxt.append((x, ta))
            if tb < y:
                nxt.append((tb, y))
        free = nxt
    if not free:
        return None
    x, y = max(free, key=lambda r: r[1] - r[0])
    if (x, y) == (a, b):
        return a, b
    if y - x < max(MIN_TRIM_TOKENS, 0.6 * (b - a)):
        return None
    return x, y


def _highlights(doc: Document, idx: SpanIndex, claims_list: list, analyses: dict) -> tuple[list, list, int]:
    sec_by_id = {s.id: s for s in doc.sections}
    cand = []
    abstract = next((s for s in doc.sections if "abstract" in s.title.lower()), None)
    for c in claims_list:
        cand.append(("claim", abstract.id if abstract else None, c["quote"], f"Key claim {c['id']}", c["claim"],
                     {"claim_id": c["id"], "evidence_hint": c["evidence_hint"]}))
    for sid, a in analyses.items():
        for k in a["key_points"]:
            cand.append(("key", sid, k["quote"], "Important", k["note"], {}))
        for k in a["complex_arguments"]:
            cand.append(("complex", sid, k["original"], "Complex argument", k["plain"], {}))
        for k in a["definitions"]:
            cand.append(("definition", sid, k["quote"], f"Definition: {k['term']}", k["plain"], {"term": k["term"]}))
    cand.sort(key=lambda c: PRIORITY[c[0]])

    highlights, taken, unmatched = [], [], []
    kept_words: list[set] = []
    used: dict[str, int] = {}  # section id -> highlighted tokens (non-claim)
    for typ, sid, quote, label, note, extra in cand:
        s = sec_by_id.get(sid) if sid else None
        hit = idx.find(quote, s.start, s.end) if s else idx.find(quote)
        if not hit:
            unmatched.append({"type": typ, "section_id": sid, "quote": quote})
            continue
        a, b, conf = hit
        n_q = len([w for w in quote.split() if norm(w)])
        if b - a > 1.6 * n_q + 4:  # a loose fuzzy match ran through figure text or other sentences
            unmatched.append({"type": typ, "section_id": sid, "quote": quote, "reason": "loose match"})
            continue
        if typ == "definition" and not _term_in(extra.get("term", ""), doc.text(a, b)):
            continue  # the quote does not contain the term it claims to define
        cut = _trim(a, b, taken)
        if cut is None:
            continue
        a, b = cut
        words = _content_words(doc.text(a, b))
        if any(_jaccard(words, k) >= NEAR_DUP for k in kept_words):
            continue  # same point already highlighted elsewhere
        owner = sid or next((x.id for x in doc.sections if x.start <= a < x.end), None)
        if typ != "claim" and owner in sec_by_id:
            sec = sec_by_id[owner]
            if used.get(owner, 0) + (b - a) > MAX_SECTION_SHARE * max(1, sec.end - sec.start):
                continue
            used[owner] = used.get(owner, 0) + (b - a)
        taken.append((a, b))
        kept_words.append(words)
        highlights.append({
            "id": f"H{len(highlights) + 1}", "type": typ, "section_id": owner, "label": label, "note": note,
            "quote": doc.text(a, b), "match_confidence": conf, "token_range": [a, b],
            "rects": idx.rects(a, b), **extra,
        })
    highlights.sort(key=lambda h: h["token_range"][0])
    return highlights, unmatched, len(cand)


def fallback_plan_item(section_id: str, a: dict) -> dict:
    """Place a section the plan model did not rank, from its own analysis."""
    d = a.get("difficulty") or 1
    claims = a.get("supports_claims") or []
    if a.get("difficulty_reason") == "analysis failed":
        return {"section_id": section_id, "bucket": "skim", "why": "This section could not be analyzed."}
    if claims:
        bucket = "study" if d >= 4 else "read"
        why = f"Backs {', '.join(claims)}; difficulty {d} of 5."
    else:
        bucket = "skim"
        why = f"Supporting detail; difficulty {d} of 5."
    return {"section_id": section_id, "bucket": bucket, "why": why}


def _term_in(term: str, text: str) -> bool:
    t = norm(term)
    if not t:
        return True
    hay = norm(text)
    return t in hay or (len(t) > 4 and t.rstrip("s") in hay)


def _sections_out(doc: Document, idx: SpanIndex, signals: dict, analyses: dict, plan: dict) -> list:
    bucket_of = {o["section_id"]: o for o in (plan or {}).get("order") or []}
    out = []
    for s in doc.sections:
        d = s.to_dict()
        d["signals"] = signals[s.id]
        d["analysis"] = analyses.get(s.id)
        p = bucket_of.get(s.id)
        d["bucket"] = p["bucket"] if p else ("skip" if s.kind in ("references", "front") else None)
        d["why"] = p["why"] if p else ""
        d["heading_rect"] = idx.line_rect(s.heading_line) if s.heading_line is not None else None
        first = doc.words[doc.tokens[s.start].words[0]] if s.end > s.start else None
        d["page"] = first.page if first else 0
        d["token_range"] = [s.start, s.end]
        out.append(d)
    return out


def pack(doc: Document, llm: BaseLLM, idx: SpanIndex, signals: dict, claims_list: list,
         analyses: dict, plan: dict, errors: list, analyzable_n: int, partial: bool = False) -> dict:
    highlights, unmatched, n_cand = _highlights(doc, idx, claims_list, analyses)
    result = {
        "title": doc.title,
        "kind": doc.kind,
        "provider": llm.name,
        "model": llm.model,
        "mock": llm.is_mock,
        "pages": [{"index": i, **p} for i, p in enumerate(doc.pages)],
        "claims": claims_list,
        "sections": _sections_out(doc, idx, signals, analyses, plan),
        "plan": plan,
        "highlights": highlights,
        "stats": {"highlights": len(highlights), "unmatched_quotes": len(unmatched),
                  "candidates": n_cand, "sections_analyzed": len(analyses),
                  "sections_total": analyzable_n},
        "unmatched": unmatched,
        "errors": errors,
    }
    if partial:
        result["partial"] = True
    return result


async def run(doc: Document, llm: BaseLLM, progress: Progress | None = None, level: str = "intermediate",
              on_update: Update | None = None) -> dict:
    idx = SpanIndex(doc)
    await _maybe(progress, "Computing section signals", 0.05)
    signals = {s.id: sig.compute(doc, s) for s in doc.sections}
    claims_list: list = []
    analyses: dict[str, dict] = {}
    errors: list[str] = []
    plan = {"summary": "", "order": [], "prerequisites": []}
    analyzable = [s for s in doc.sections if s.kind == "body" and s.end - s.start >= MIN_SECTION_TOKENS]
    emit_lock = asyncio.Lock()

    async def emit(stage: str, frac: float, *, partial: bool = True):
        await _maybe(progress, stage, frac)
        if on_update:
            result = pack(doc, llm, idx, signals, claims_list, analyses, plan, errors, len(analyzable), partial)
            await _maybe(on_update, result)

    await emit("Opening the document", 0.06)

    await _maybe(progress, "Finding the main claims", 0.1)
    ctext = _claims_text(doc)
    claims = await call_validated(llm, render("claims", text=ctext), "claims", {"text": ctext}, ClaimsOut)
    claims_list = [c.model_dump() for c in claims.claims]
    claims_brief = json.dumps([{"id": c["id"], "claim": c["claim"]} for c in claims_list])
    await emit("Found the main claims", 0.14)

    sem = asyncio.Semaphore(CONCURRENCY)
    done = 0

    async def one(s: Section):
        nonlocal done
        text = doc.section_text(s)[:MAX_SECTION_CHARS]
        sg = signals[s.id]
        budget = section_budget(sg["n_words"])
        prompt = render("section", title=doc.title, claims=claims_brief, section_title=s.title,
                        section_text=text, budget=budget, **sg)
        ctx = {"section_text": text, "section_title": s.title, "signals": sg, "claims_list": claims_list,
               "budget": budget}
        async with sem:
            try:
                a = await call_validated(llm, prompt, "section", ctx, SectionAnalysis)
                analyses[s.id] = a.model_dump()
            except Exception as e:  # one bad section must not sink the document
                errors.append(f"{s.id} {s.title}: {e}")
                analyses[s.id] = SectionAnalysis(difficulty=1, difficulty_reason="analysis failed").model_dump()
        async with emit_lock:
            done += 1
            await emit(f"Analyzing {s.title}", 0.15 + 0.65 * done / max(1, len(analyzable)))

    await asyncio.gather(*(one(s) for s in analyzable))

    await _maybe(progress, "Building the reading plan", 0.85)
    plan_input = [{
        "id": s.id, "title": s.title, "n_words": signals[s.id]["n_words"],
        "difficulty": analyses[s.id]["difficulty"], "difficulty_reason": analyses[s.id]["difficulty_reason"],
        "supports_claims": analyses[s.id]["supports_claims"], "prerequisites": analyses[s.id]["prerequisites"],
    } for s in analyzable]
    try:
        plan = (await call_validated(llm, render("plan", sections=json.dumps(plan_input), level=level), "plan",
                                     {"sections": plan_input, "level": level}, ReadingPlan)).model_dump()
    except Exception as e:
        errors.append(f"plan: {e}")
        plan = {"summary": "", "order": [], "prerequisites": [], "fallback": True}
    valid = {s.id for s in analyzable}
    plan["order"] = [o for o in plan["order"] if o["section_id"] in valid]
    seen = {o["section_id"] for o in plan["order"]}
    for s in analyzable:
        if s.id not in seen:
            plan["order"].append(fallback_plan_item(s.id, analyses[s.id]))
    if plan.get("fallback") and not plan["prerequisites"]:
        pre: list[str] = []
        for s in analyzable:
            for x in analyses[s.id]["prerequisites"]:
                if x.lower() not in {p.lower() for p in pre}:
                    pre.append(x)
        plan["prerequisites"] = pre[:8]

    await emit("Mapping highlights onto the paper", 0.95, partial=False)
    return pack(doc, llm, idx, signals, claims_list, analyses, plan, errors, len(analyzable), partial=False)
