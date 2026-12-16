"""E2: the same quality audit applied to both released corpora (and to raw HPLT 2.0 Somali).

Full pass, every record (python -E -s e2_audit.py):
  exact duplicates under SomaliWeb v1's own key (lowercase + whitespace collapse, SHA-256),
  U+FFFD, e-mail addresses, URLs, phone-like numbers, HTML tags, boilerplate lines.
Seeded sample (100,000 records per corpus, by hash of the record id):
  ftfy as SomaliWeb v1 counts it (ftfy.fix_text changes anything: includes curly-quote and
  ligature changes) vs real mojibake (ftfy.fix_encoding changes the text);
Seeded sample (10,000 document records per corpus):
  characters in paragraphs that langdetect (SomaliWeb v1's own detector) does not label Somali.
Ours is reported for all records and for document records only (sentence sources excluded).
Placeholders our pipeline inserts (⟨url⟩, ⟨email⟩, ⟨phone⟩) do not match the patterns.
"""
from __future__ import annotations

import collections
import multiprocessing as mp
import re
import sys
import time

import ftfy
import pyarrow.parquet as pq

from common import HPLT_RAW, SENTENCE_SOURCES, iter_batches, norm_hash, our_files, save, stable_unit, their_files

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)*\.[A-Za-z]{2,}")
URL = re.compile(r"https?://\S+|\bwww\.\S+", re.I)
PHONE = re.compile(r"(?:\+|\b00)\d[\d \-]{7,15}\d|\b0?6[1-9]\d{7}\b")
HTML = re.compile(r"</?(?:p|div|span|br|a|img|script|style|li|ul|ol|table|td|tr|h[1-6]|iframe|meta|link)\b[^>\n]{0,200}>", re.I)
BOILER = re.compile(
    r"copyright|all rights reserved|xuquuqda (?:oo )?dhan|cookie|privacy policy|terms of (?:use|service)|"
    r"read more|akhri (?:wax|warbixin)|share (?:on|this)|follow us|subscribe|sign up|log ?in\b|"
    r"posted by|leave a (?:comment|reply)|^\s*(?:home|menu|search)\s*$|(?:\s[|»]\s.*){3,}", re.I)
FTFY_SAMPLE = 100_000
PARA_SAMPLE = 10_000


def scan(batch):
    texts, sources, ids = batch
    c = collections.Counter()
    hashes = []
    for t, s, i in zip(texts, sources, ids):
        doc = s not in SENTENCE_SOURCES
        keys = ("all", "doc") if doc else ("all",)
        lines = [l for l in t.split("\n") if l.strip()]
        nb = sum(1 for l in lines if len(l) < 300 and BOILER.search(l))
        flags = {
            "records": 1, "words": len(t.split()),
            "fffd": "�" in t, "email": bool(EMAIL.search(t)), "url": bool(URL.search(t)),
            "phone": bool(PHONE.search(t)), "html": bool(HTML.search(t)),
            "boilerplate_doc": nb > 0, "boilerplate_lines": nb, "lines": len(lines),
        }
        for k in keys:
            for f, v in flags.items():
                c[f"{k}:{f}"] += int(v)
        hashes.append((norm_hash(t), doc))
    return c, hashes


def batches(files, id_col):
    for b in iter_batches(files, ["text", "source", id_col] if id_col != "source" else ["text", "source"], 5000):
        yield b["text"], b["source"], b[id_col]


def full_pass(name, files, id_col="id"):
    total = collections.Counter()
    seen = set()
    dup = collections.Counter()
    t0 = time.time()
    with mp.Pool(7) as pool:
        for c, hashes in pool.imap(scan, batches(files, id_col), chunksize=1):
            total.update(c)
            for h, doc in hashes:
                if h in seen:
                    dup["all"] += 1
                    if doc:
                        dup["doc"] += 1
                else:
                    seen.add(h)
    total["all:exact_dup"] = dup["all"]
    total["doc:exact_dup"] = dup["doc"]
    print(name, "full pass", round(time.time() - t0), "s", flush=True)
    return dict(total)


def ftfy_sample(texts):
    n = changed = enc = 0
    for t in texts:
        n += 1
        changed += ftfy.fix_text(t) != t
        enc += ftfy.fix_encoding(t) != t
    return {"n": n, "ftfy_fix_text_changed": changed, "ftfy_fix_encoding_changed": enc,
            "share_fix_text": round(changed / n, 4), "share_real_mojibake": round(enc / n, 4)}


def para_sample(texts):
    from langdetect import DetectorFactory, LangDetectException, detect
    DetectorFactory.seed = 0
    n = chars = bad_chars = docs_bad = 0
    for t in texts:
        n += 1
        bad_here = 0
        for p in t.split("\n"):
            if len(p.strip()) < 20:
                continue
            chars += len(p)
            try:
                lang = detect(p)
            except LangDetectException:
                lang = "none"
            if lang != "so":
                bad_chars += len(p)
                bad_here += len(p)
        docs_bad += bad_here >= 200
    return {"docs": n, "share_chars_non_somali_paragraphs": round(bad_chars / chars, 4),
            "share_docs_with_200plus_non_somali_chars": round(docs_bad / n, 4)}


def samples(files, id_col, rate, doc_only=False):
    for b in iter_batches(files, ["text", "source", id_col] if id_col != "source" else ["text", "source"]):
        for t, s, i in zip(b["text"], b["source"], b[id_col]):
            if doc_only and s in SENTENCE_SOURCES:
                continue
            if stable_unit("audit0:" + str(i)) < rate:
                yield t


def main():
    t0 = time.time()
    out = {}
    corpora = {"somaliweb_v1": (their_files(), "id", 819_322, 819_322),
               "somali_nlp_corpus": (our_files(), "id", 7_913_008, 3_700_654)}
    for name, (files, idc, n_all, n_doc) in corpora.items():
        res = {"full": full_pass(name, files, idc)}
        res["ftfy_sample_all"] = ftfy_sample(samples(files, idc, FTFY_SAMPLE / n_all))
        if name == "somali_nlp_corpus":
            res["ftfy_sample_doc"] = ftfy_sample(samples(files, idc, FTFY_SAMPLE / n_doc, True))
        res["paragraph_lid_doc"] = para_sample(samples(files, idc, PARA_SAMPLE / n_doc, True))
        out[name] = res
        print(name, {k: v for k, v in res.items() if k != "full"}, flush=True)
        save("e2_audit.json", out)
    # raw HPLT 2.0 som_Latn: tests the "56.1% mojibake" claim on the input it was made about
    hplt = sorted(HPLT_RAW.glob("*.parquet"))
    n = sum(pq.ParquetFile(f).metadata.num_rows for f in hplt)
    def hplt_texts():
        for b in iter_batches(hplt, ["text"]):
            for t in b["text"]:
                if stable_unit("audit0:" + norm_hash(t)) < FTFY_SAMPLE / n:
                    yield t
    out["hplt2_raw_som_Latn"] = {"records": n, "ftfy_sample": ftfy_sample(hplt_texts())}
    print(out["hplt2_raw_som_Latn"], flush=True)
    out["elapsed_s"] = round(time.time() - t0)
    save("e2_audit.json", out)


if __name__ == "__main__":
    main()
