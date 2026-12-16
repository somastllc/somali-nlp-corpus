"""E4 (+ near-duplicate part of E2): MinHash near-duplicates within and across the two corpora.

Settings are SomaliWeb v1's (configs/pipeline.yaml), which are also ours: lowercased word 3-gram
shingles, k=64 MinHash, LSH with b=16 bands of r=4 rows, exact Jaccard >= 0.80.
A = SomaliWeb v1 (all 819,322 docs). B = Somali NLP Corpus document records (sentence sources
NLLB, MT560, OPUS are excluded: they are not near-deduplicated by design and SomaliWeb has none).
Candidate pairs: within A and within B, each doc is paired with the first doc sharing a band key
(star); across, each doc is paired with one doc of the other corpus sharing a band key.
Pairs whose MinHash estimate is below 0.6 (more than 3 standard errors under 0.8) are not
verified; all others are verified with exact Jaccard.
Outputs results/e4_overlap.json.
"""
from __future__ import annotations

import multiprocessing as mp
import sys
import time
import zlib

import numpy as np

from common import SENTENCE_SOURCES, iter_batches, norm_hash, our_files, save, their_files

K, B, R, TAU = 64, 16, 4, 0.80
P = np.uint64((1 << 31) - 1)
_rng = np.random.default_rng(0)
A_ = _rng.integers(1, int(P), size=K, dtype=np.int64).astype(np.uint64)
B_ = _rng.integers(0, int(P), size=K, dtype=np.int64).astype(np.uint64)


def shingles(text):
    toks = text.lower().split()
    if len(toks) < 3:
        return np.empty(0, dtype=np.uint32)
    return np.unique(np.fromiter((zlib.crc32(" ".join(toks[i:i + 3]).encode("utf-8"))
                                  for i in range(len(toks) - 2)), dtype=np.uint32, count=len(toks) - 2))


def sigs(texts):
    out = np.full((len(texts), K), np.iinfo(np.uint32).max, dtype=np.uint32)
    for n, t in enumerate(texts):
        s = shingles(t).astype(np.uint64)
        if s.size:
            out[n] = ((A_[:, None] * s[None, :] + B_[:, None]) % P).min(axis=1).astype(np.uint32)
    return out


LIMIT = int(sys.argv[1]) if len(sys.argv) > 1 else None  # smoke test: batches per corpus


def docs(which):
    """Yield batches of texts for A (theirs) or B (our document records)."""
    files = their_files() if which == "A" else our_files()
    n = 0
    for b in iter_batches(files, ["text", "source"], 5000):
        texts = [t for t, s in zip(b["text"], b["source"]) if which == "A" or s not in SENTENCE_SOURCES]
        if not texts:
            continue
        if LIMIT is not None and n >= LIMIT:
            return
        n += 1
        yield texts


def signatures(which, pool):
    out, words, hashes, chunk = [], [], [], []
    def flush():
        out.extend(pool.map(sigs, chunk, chunksize=1))
        chunk.clear()
    for texts in docs(which):
        words.extend(len(t.split()) for t in texts)
        hashes.extend(norm_hash(t) for t in texts)
        chunk.append(texts)
        if len(chunk) >= 28:
            flush()
    flush()
    return np.concatenate(out), np.array(words, dtype=np.int64), hashes


def band_keys(sig):
    v = np.ascontiguousarray(sig).view(np.uint64)  # 32 uint64 per row: 2 per band
    keys = np.empty((sig.shape[0], B), dtype=np.uint64)
    with np.errstate(over="ignore"):
        for j in range(B):
            keys[:, j] = v[:, 2 * j] ^ (v[:, 2 * j + 1] * np.uint64(0x9E3779B97F4A7C15))
    return keys


def star_pairs(keys, valid):
    pairs = []
    for j in range(B):
        k = keys[:, j]
        idx = np.nonzero(valid)[0]
        order = idx[np.argsort(k[idx], kind="stable")]
        if len(order) == 0:
            continue
        ks = k[order]
        start = np.r_[True, ks[1:] != ks[:-1]]
        first = order[np.maximum.accumulate(np.where(start, np.arange(len(order)), 0))]
        m = ~start
        pairs.append(np.stack([first[m], order[m]], 1))
    return np.unique(np.concatenate(pairs), axis=0) if pairs else np.empty((0, 2), dtype=np.int64)


def cross_pairs(ka, kb, va, vb):
    """For every A doc, one B doc sharing a band key (and vice versa)."""
    pairs = []
    for j in range(B):
        ib = np.nonzero(vb)[0]
        ob = ib[np.argsort(kb[ib, j], kind="stable")]
        sb = kb[ob, j]
        ia = np.nonzero(va)[0]
        pos = np.searchsorted(sb, ka[ia, j])
        pos[pos == len(sb)] = 0
        hit = sb[pos] == ka[ia, j]
        pairs.append(np.stack([ia[hit], ob[pos[hit]]], 1))
        oa = ia[np.argsort(ka[ia, j], kind="stable")]
        sa = ka[oa, j]
        pos = np.searchsorted(sa, kb[ib, j])
        pos[pos == len(sa)] = 0
        hit = sa[pos] == kb[ib, j]
        pairs.append(np.stack([oa[pos[hit]], ib[hit]], 1))
    return np.unique(np.concatenate(pairs), axis=0)


def estimate(sa, sb, pairs):
    return (sa[pairs[:, 0]] == sb[pairs[:, 1]]).mean(axis=1)


def shingle_sets(which, needed, pool):
    needed = set(needed.tolist())
    out, base = {}, 0
    for texts in docs(which):
        sel = [(base + n, t) for n, t in enumerate(texts) if base + n in needed]
        for (i, _), s in zip(sel, pool.map(shingles, [t for _, t in sel], chunksize=64)):
            out[i] = s
        base += len(texts)
    return out


def jaccard(x, y):
    if x.size == 0 or y.size == 0:
        return 0.0
    inter = np.intersect1d(x, y, assume_unique=True).size
    return inter / (x.size + y.size - inter)


def verify(pairs, sx, sy):
    return np.array([jaccard(sx[i], sy[j]) >= TAU for i, j in pairs], dtype=bool)


def removable(n, pairs):
    parent = np.arange(n)
    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for i, j in pairs:
        ri, rj = find(i), find(j)
        if ri != rj:
            parent[max(ri, rj)] = min(ri, rj)
    roots = np.array([find(i) for i in range(n)])
    return int(n - len(np.unique(roots))), int(len(np.unique(roots[np.isin(np.arange(n), pairs.ravel())])))


def main():
    t0 = time.time()
    out = {"settings": {"shingle": "word-3", "k": K, "bands": B, "rows": R, "tau": TAU, "verify_if_estimate_ge": 0.6}}
    with mp.Pool(7) as pool:
        sa, wa, ha = signatures("A", pool)
        print("A sigs", sa.shape, round(time.time() - t0), flush=True)
        sb, wb, hb = signatures("B", pool)
        print("B sigs", sb.shape, round(time.time() - t0), flush=True)
        empty_a, empty_b = (sa == np.iinfo(np.uint32).max).all(1), (sb == np.iinfo(np.uint32).max).all(1)
        ka, kb = band_keys(sa), band_keys(sb)
        pa, pb, px = star_pairs(ka, ~empty_a), star_pairs(kb, ~empty_b), cross_pairs(ka, kb, ~empty_a, ~empty_b)
        pa, pb, px = pa[estimate(sa, sa, pa) >= 0.6], pb[estimate(sb, sb, pb) >= 0.6], px[estimate(sa, sb, px) >= 0.6]
        print("candidate pairs A/B/cross", len(pa), len(pb), len(px), round(time.time() - t0), flush=True)
        need_a = np.unique(np.concatenate([pa.ravel(), px[:, 0]]))
        need_b = np.unique(np.concatenate([pb.ravel(), px[:, 1]]))
        del ka, kb
        sh_a = shingle_sets("A", need_a, pool)
        sh_b = shingle_sets("B", need_b, pool)
        print("shingle sets", len(sh_a), len(sh_b), round(time.time() - t0), flush=True)
    va, vb, vx = verify(pa, sh_a, sh_a), verify(pb, sh_b, sh_b), verify(px, sh_a, sh_b)
    ra, ia = removable(len(sa), pa[va])
    rb, ib = removable(len(sb), pb[vb])
    a_in_b = np.zeros(len(sa), bool); a_in_b[px[vx, 0]] = True
    b_in_a = np.zeros(len(sb), bool); b_in_a[px[vx, 1]] = True
    hb_set = set(hb)
    a_exact = np.array([h in hb_set for h in ha])
    out.update({
        "somaliweb_v1": {"docs": len(sa), "words": int(wa.sum()),
                         "near_dup_docs_removable_at_0.80": ra, "share_removable": round(ra / len(sa), 4),
                         "docs_in_near_dup_clusters": ia},
        "somali_nlp_corpus_documents": {"docs": len(sb), "words": int(wb.sum()),
                                        "near_dup_docs_removable_at_0.80": rb, "share_removable": round(rb / len(sb), 4),
                                        "docs_in_near_dup_clusters": ib},
        "overlap": {
            "somaliweb_docs_exactly_in_ours": int(a_exact.sum()),
            "somaliweb_docs_exact_or_near_in_ours": int((a_exact | a_in_b).sum()),
            "share_somaliweb_docs_in_ours": round(float((a_exact | a_in_b).mean()), 4),
            "share_somaliweb_words_in_ours": round(float(wa[a_exact | a_in_b].sum() / wa.sum()), 4),
            "our_docs_with_match_in_somaliweb": int(b_in_a.sum()),
            "our_document_words_not_in_somaliweb": int(wb[~b_in_a].sum()),
            "share_our_document_words_not_in_somaliweb": round(float(wb[~b_in_a].sum() / wb.sum()), 4)},
        "candidate_pairs_verified": {"A": int(len(pa)), "B": int(len(pb)), "cross": int(len(px))},
        "elapsed_s": round(time.time() - t0)})
    print(out, flush=True)
    save("e4_overlap_smoke.json" if LIMIT else "e4_overlap.json", out)


if __name__ == "__main__":
    main()
