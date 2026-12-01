"""Part 6 — GraphRAG: answer by walking the knowledge graph, not by ranking chunks.

    seeds     entities/symbols named in the question  +  pages BM25 likes best
    expand    breadth-first walk up to `hops`, skipping structural edges and hub nodes
    textualize  typed facts  "head -[REL]-> tail  (source; evidence)"  + best chunk per reached page

Global/community summaries (Edge et al., 2024) are a stretch goal; this is the *local* variant.

    python -m kb.graph_rag "Can I use the 3D view together with map mode?"
    python -m kb.graph_rag --related "map mode"
"""
from __future__ import annotations

import argparse
import re
from collections import deque
from functools import lru_cache

from . import llm
from .flat_rag import generate
from .graph_build import canon, load
from .retriever import get_retriever, tokenize

SKIP_RELATIONS = {"IN_SECTION", "NEXT", "MEMBER_OF"}   # structural: they connect everything to everything
HUB_DEGREE = 40                                        # do not expand *through* nodes busier than this
MAX_FACTS = 40
MAX_PAGES = 6


@lru_cache(maxsize=1)
def graph():
    return load()


def _label(g, n: str) -> str:
    return g.nodes[n].get("label", n)


# --------------------------------------------------------------------------- seeds
def seeds(question: str, g=None, k_pages: int = 3) -> list[str]:
    """Return seed node ids for the question, most specific first, no duplicates:
      1. every Symbol / Entity node whose canonical label occurs in the question
         (match whole words; for single-word labels require length >= 4 to avoid noise),
      2. the pages of the top-`k_pages` BM25 chunks for the question ("page:<slug>").
    """
    g = g or graph()
    text = re.sub(r"[`'\"]", "", question).lower()
    labels = _concept_labels(g)
    out: list[str] = []
    taken = [False] * len(text)
    for label, node in labels:                     # longest labels first: "map mode" before "map"
        for m in re.finditer(r"(?<![\w.])" + re.escape(label) + r"(?![\w])", text):
            if any(taken[m.start():m.end()]):
                continue                           # already covered by a longer label
            for i in range(m.start(), m.end()):
                taken[i] = True
            if node not in out:
                out.append(node)
    for hit in get_retriever().search(question, k_pages * 3):
        pid = f"page:{hit['slug']}"
        if pid in g and pid not in out:
            out.append(pid)
            if sum(n.startswith("page:") for n in out) >= k_pages:
                break
    return out


def _concept_labels(g) -> list[tuple[str, str]]:
    """(canonical label, node id) for Symbol/Entity nodes, longest label first."""
    key = id(g)
    if _LABEL_CACHE.get("key") != key:
        pairs = []
        for n, d in g.nodes(data=True):
            if not (n.startswith("sym:") or n.startswith("ent:")):
                continue
            lab = canon(d.get("label", n.split(":", 1)[1]))
            if not lab or (" " not in lab and "." not in lab and len(lab) < 4):
                continue                           # short single words ("id", "map") are noise
            pairs.append((lab, n))
        pairs.sort(key=lambda p: (-len(p[0]), p[1]))
        _LABEL_CACHE.update(key=key, pairs=pairs)
    return _LABEL_CACHE["pairs"]


_LABEL_CACHE: dict = {}


# --------------------------------------------------------------------------- expand
def expand(g, start: list[str], hops: int = 2) -> tuple[set[str], list[tuple]]:
    """Breadth-first walk from the seeds over edges in BOTH directions (g.out_edges and
    g.in_edges), up to `hops` steps. Ignore edges whose relation is in SKIP_RELATIONS.
    A node with total degree > HUB_DEGREE may be reached but is not expanded further
    (seeds are always expanded). Returns (visited nodes, list of traversed edges as
    (u, v, data) tuples, each edge once)."""
    start = [s for s in dict.fromkeys(start) if s in g]
    seed_set = set(start)
    visited: set[str] = set(start)
    edges: list[tuple] = []
    seen_edges: set = set()
    frontier = deque((s, 0) for s in start)
    while frontier:
        n, depth = frontier.popleft()
        if depth >= hops:
            continue
        if n not in seed_set and g.degree(n) > HUB_DEGREE:
            continue                                 # reach hubs, never walk through them
        nbrs = [(u, v, k, d) for u, v, k, d in g.out_edges(n, keys=True, data=True)] + \
               [(u, v, k, d) for u, v, k, d in g.in_edges(n, keys=True, data=True)]
        for u, v, k, d in nbrs:
            if d.get("relation") in SKIP_RELATIONS:
                continue
            if (u, v, k) not in seen_edges:
                seen_edges.add((u, v, k))
                edges.append((u, v, d))
            other = v if u == n else u
            if other not in visited:
                visited.add(other)
                frontier.append((other, depth + 1))
    return visited, edges


# --------------------------------------------------------------------------- textualize
def _edge_score(d: dict, question_tokens: set[str], g, u, v) -> float:
    """Prefer semantic (llm) edges and edges whose endpoints share words with the question."""
    words = set(tokenize(_label(g, u) + " " + _label(g, v)))
    return {"llm": 3.0, "derived": 1.0}.get(d.get("layer"), 0.5) + len(words & question_tokens)


def textualize(g, question: str, nodes: set[str], edges: list[tuple]) -> tuple[str, list[str]]:
    """Turn the subgraph into LLM context. Returns (context text, page slugs used).

    * Facts: keep llm-layer and RELATED/LINKS_TO/MENTIONS edges, rank them with _edge_score,
      keep the top MAX_FACTS, one line each:
          Chart.layout -[REQUIRES]-> chart.load   [graph-nexus-api-chart-layout] "evidence..."
      (llm edges carry an evidence quote; other edges just the source slug).
    * Passages: for the reached pages (page:<slug> nodes), rank them by how many kept facts
      cite them, keep MAX_PAGES, and add the best BM25 chunk *from that page* for the question.
      Format passages as "[slug] text" so generate() can cite them.
    """
    qtok = set(tokenize(question))
    keep_rel = {"RELATED", "LINKS_TO", "MENTIONS"}
    cand = [(u, v, d) for u, v, d in edges if d.get("layer") == "llm" or d.get("relation") in keep_rel]
    # RELATED is added in both directions: keep one of each pair
    uniq, seen = [], set()
    for u, v, d in cand:
        key = (d.get("relation"), *sorted((u, v))) if d.get("relation") == "RELATED" else (u, v, d.get("relation"))
        if key not in seen:
            seen.add(key)
            uniq.append((u, v, d))
    uniq.sort(key=lambda e: -_edge_score(e[2], qtok, g, e[0], e[1]))
    facts = uniq[:MAX_FACTS]

    lines, cites = [], {}
    for u, v, d in facts:
        src = d.get("source", "")
        pages_here = [p[5:] for p in (u, v) if p.startswith("page:")]
        if src and src not in ("derived", "api", "similar"):
            pages_here.append(src)
        for p in dict.fromkeys(pages_here):
            cites[p] = cites.get(p, 0) + 1
        tag = src if src and src not in ("derived", "api", "similar") else ", ".join(dict.fromkeys(pages_here))
        line = f"{_label(g, u)} -[{d.get('relation')}]-> {_label(g, v)}"
        if d.get("weight"):
            line += f" (shared={d['weight']})"
        if tag:
            line += f"   [{tag}]"
        if d.get("evidence"):
            line += f' "{d["evidence"]}"'
        lines.append(line)

    # pages reached by the walk, ranked by how many kept facts cite them, plus a bonus for pages that
    # BM25 itself ranks high for the question (without it, well-linked hub pages crowd out the seeds)
    retr = get_retriever()
    bm_rank = {}
    for hit in retr.search(question, 12):
        bm_rank.setdefault(hit["slug"], len(bm_rank))
    reached = [n[5:] for n in nodes if n.startswith("page:")]
    bonus = lambda s: max(0, 6 - 2 * bm_rank[s]) if s in bm_rank else 0     # +6, +4, +2 for top-3 pages
    reached.sort(key=lambda s: (-(cites.get(s, 0) + bonus(s)), s))
    top_pages = reached[:MAX_PAGES]
    passages = []
    for slug in top_pages:
        best = _best_chunk(retr, slug, qtok)
        if best:
            passages.append(f"[{slug}] {best['text']}")
    context = "Graph facts:\n" + ("\n".join(lines) or "(none)") + "\n\nPassages:\n" + "\n\n".join(passages)
    return context, top_pages


def _best_chunk(retr, slug: str, qtok: set[str]):
    """Best BM25 chunk of one page for the question tokens."""
    idx = _page_chunk_index(retr).get(slug, [])
    if not idx:
        return None
    scores = retr.bm25.scores(list(qtok)) if qtok else None
    if scores is None:
        return retr.chunks[idx[0]]
    return retr.chunks[max(idx, key=lambda i: (scores[i], -i))]


_CHUNK_IDX: dict = {}


def _page_chunk_index(retr) -> dict[str, list[int]]:
    if _CHUNK_IDX.get("id") != id(retr):
        idx: dict[str, list[int]] = {}
        for i, c in enumerate(retr.chunks):
            idx.setdefault(c["slug"], []).append(i)
        _CHUNK_IDX.update(id=id(retr), idx=idx)
    return _CHUNK_IDX["idx"]


# --------------------------------------------------------------------------- answer
def answer(question: str, hops: int = 2, hybrid: bool = False) -> dict:
    """GraphRAG answer. hybrid=True also appends the flat-RAG top-4 chunks (graph + text)."""
    g = graph()
    start = seeds(question, g)
    nodes, edges = expand(g, start, hops)
    context, pages = textualize(g, question, nodes, edges)
    if hybrid:
        extra = [c for c in get_retriever().search(question, 4) if c["slug"] not in pages]
        context += "\n\n" + "\n\n".join(f"[{c['slug']}] {c['text']}" for c in extra)
        pages += list(dict.fromkeys(c["slug"] for c in extra))
    return {"answer": generate(question, context), "pages": pages, "seeds": start[:10],
            "subgraph": {"nodes": len(nodes), "edges": len(edges)},
            "context_tokens": llm.approx_tokens(context)}


def related(entity: str, g=None) -> list[str]:
    """Every semantic (llm-layer) edge touching an entity, for exploration in class."""
    g = g or graph()
    key = canon(entity)
    nodes = [n for n, d in g.nodes(data=True) if canon(d.get("label", "")) == key]
    out = []
    for n in nodes:
        for u, v, d in list(g.out_edges(n, data=True)) + list(g.in_edges(n, data=True)):
            if d.get("layer") == "llm":
                out.append(f"{_label(g, u)} -[{d['relation']}]-> {_label(g, v)}  [{d['source']}]")
    return sorted(set(out))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("question", nargs="*")
    ap.add_argument("--related")
    ap.add_argument("--hybrid", action="store_true")
    args = ap.parse_args()
    if args.related:
        print("\n".join(related(args.related)) or "(no semantic edges: did you build with the LLM layer?)")
    else:
        q = " ".join(args.question) or "Can I use the 3D view together with map mode?"
        out = answer(q, hybrid=args.hybrid)
        print(out["answer"], "\n\npages:", ", ".join(out["pages"]))
        print("seeds:", out["seeds"], "| subgraph:", out["subgraph"])
