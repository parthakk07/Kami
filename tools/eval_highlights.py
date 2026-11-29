"""Measure highlight quality on a paper, caching every LLM reply on disk.

    set -a; . ./.env; set +a
    .venv/bin/python tools/eval_highlights.py --label after [--pdf samples/attention.pdf] [--offline]

Replies are cached in .eval_cache/ keyed by the exact prompt, so re-running with unchanged prompts
costs nothing and post-processing changes (spans, dedup) can be re-scored offline.
Writes .eval_cache/results/<label>.json and prints the metrics.

    .venv/bin/python tools/eval_highlights.py --rescore baseline

re-runs quote matching and highlight selection with the current code on the model answers stored in
an earlier result, with no LLM calls, and writes .eval_cache/results/<label>-rescored.json.
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import re
import sys
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pipeline import analyze  # noqa: E402
from pipeline.llm import BaseLLM, LLMError, extract_json, get_llm  # noqa: E402
from pipeline.parse import parse_pdf  # noqa: E402
from pipeline.spans import SpanIndex, norm  # noqa: E402

CACHE = ROOT / ".eval_cache"
STOP = set("a an the of to in on for and or is are be by with as that this it its we our from at which can".split())


class CachedLLM(BaseLLM):
    def __init__(self, inner: BaseLLM | None, offline: bool):
        self.inner, self.offline = inner, offline
        self.name = inner.name if inner else "cache"
        self.model = inner.model if inner else "cache"
        self.is_mock = bool(inner and inner.is_mock)
        self.hits = self.misses = 0
        self.models: set[str] = set()

    async def complete(self, prompt: str, kind: str, ctx: dict) -> str:
        key = hashlib.sha256(prompt.encode()).hexdigest()[:24]
        p = CACHE / "llm" / f"{key}.json"
        if p.exists():
            d = json.loads(p.read_text())
            self.hits += 1
            self.models.add(d["model"])
            return d["raw"]
        if self.offline or self.inner is None:
            raise LLMError(f"cache miss for {kind} in offline mode")
        raw = await self.inner.complete(prompt, kind, ctx)
        self.misses += 1
        self.models.add(self.inner.model)
        try:
            extract_json(raw)
        except ValueError:  # do not cache a broken reply; the retry prompt differs anyway
            return raw
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({"kind": kind, "model": self.inner.model, "raw": raw}))
        return raw


def _content(t: str) -> set[str]:
    return {w for w in (norm(x) for x in t.split()) if w and w not in STOP and len(w) > 2}


def metrics(result: dict, n_tokens: int, body_tokens: int) -> dict:
    hs = result["highlights"]
    st = result["stats"]
    by_type: dict[str, int] = {}
    for h in hs:
        by_type[h["type"]] = by_type.get(h["type"], 0) + 1
    ranges = [tuple(h["token_range"]) for h in hs]
    overlap_pairs = sum(1 for (a, b), (c, d) in combinations(ranges, 2) if min(b, d) > max(a, c))
    covered = set()
    for a, b in ranges:
        covered.update(range(a, b))
    near_dup = 0
    for x, y in combinations(hs, 2):
        A, B = _content(x["quote"]), _content(y["quote"])
        if A and B and len(A & B) / len(A | B) >= 0.5:
            near_dup += 1
    defs = [h for h in hs if h["type"] == "definition"]
    def_ok = sum(1 for h in defs if norm(h.get("term", "")) and norm(h.get("term", "")) in norm(h["quote"]))
    lens = [b - a for a, b in ranges] or [0]
    cand = st["candidates"]
    matched = cand - st["unmatched_quotes"]
    return {
        "highlights": len(hs),
        "by_type": by_type,
        "candidates": cand,
        "match_rate": round(matched / cand, 3) if cand else None,
        "dropped_in_selection": matched - len(hs),
        "overlapping_pairs_shown": overlap_pairs,
        "near_duplicate_pairs": near_dup,
        "fuzzy_matches": sum(1 for h in hs if h["match_confidence"] < 1.0),
        "highlighted_share_of_body": round(len(covered) / max(1, body_tokens), 3),
        "highlights_per_1k_words": round(1000 * len(hs) / max(1, body_tokens), 1),
        "mean_len_tokens": round(sum(lens) / len(lens), 1),
        "long_spans_over_45": sum(1 for x in lens if x > 45),
        "definitions_with_term_in_quote": f"{def_ok}/{len(defs)}",
        "sections_failed": sum(1 for e in result["errors"] if not e.startswith("plan")),
    }


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--label")
    ap.add_argument("--rescore", metavar="LABEL", help="re-score a saved result with the current selection code")
    ap.add_argument("--pdf", default=str(ROOT / "samples" / "attention.pdf"))
    ap.add_argument("--offline", action="store_true", help="never call the provider; fail on cache miss")
    args = ap.parse_args()
    if not (args.label or args.rescore):
        ap.error("give --label or --rescore")
    doc = parse_pdf(Path(args.pdf).read_bytes())
    body = sum(s.end - s.start for s in doc.sections if s.kind == "body")
    if args.rescore:
        saved = json.loads((CACHE / "results" / f"{args.rescore}.json").read_text())["result"]
        analyses = {s["id"]: s["analysis"] for s in saved["sections"] if s.get("analysis")}
        hs, unmatched, n = analyze._highlights(doc, SpanIndex(doc), saved["claims"], analyses)
        res = {"highlights": hs, "stats": {"candidates": n, "unmatched_quotes": len(unmatched)},
               "errors": saved.get("errors", [])}
        m = metrics(res, len(doc.tokens), body)
        models = json.loads((CACHE / "results" / f"{args.rescore}.json").read_text())["metrics"].get("llm_cache", {}).get("models")
        m["source"] = f"model answers from {args.rescore!r} ({', '.join(models or [saved.get('model', '?')])}), current selection code"
        (CACHE / "results" / f"{args.rescore}-rescored.json").write_text(json.dumps({"metrics": m}, indent=1))
        print(json.dumps(m, indent=1))
        return
    inner = None if args.offline else get_llm()
    llm = CachedLLM(inner, args.offline)
    analyze.CONCURRENCY = 1  # one request in flight: cheap keys 402 on parallel reservations
    result = await analyze.run(doc, llm)
    m = metrics(result, len(doc.tokens), body)
    m["llm_cache"] = {"hits": llm.hits, "misses": llm.misses, "models": sorted(llm.models)}
    out = CACHE / "results"
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{args.label}.json").write_text(json.dumps({"metrics": m, "result": result}, indent=1))
    print(json.dumps(m, indent=1))
    for e in result["errors"]:
        print("error:", re.sub(r"\s+", " ", e)[:160], file=sys.stderr)


if __name__ == "__main__":
    asyncio.run(main())
