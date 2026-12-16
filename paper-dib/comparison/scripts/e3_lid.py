"""E3: Somali language identification, langdetect (SomaliWeb v1) vs lingua (ours).

Test sets:
  their: SomaliWeb v1 benchmarks/lid/multilingual_samples.csv (200 rows, 40 each en/so/ar/fr/sw)
  flores: our FLORES+ set paper/lid_benchmark/eval_all.jsonl (46,872 rows; so, om, sw, am, en, it, ar;
          dev+devtest, four length variants)
langdetect is run as in their lid_benchmark.py (DetectorFactory.seed=0, top-1 of detect_langs).
lingua is the Python binding restricted to the 11 languages our Rust pipeline uses; the Rust
pipeline binary's Somali precision/recall are reported alongside to confirm they agree.
Somali precision/recall/F1 with 95% bootstrap CIs (500 resamples, seed 0, as in their paper).
"""
from __future__ import annotations

import collections
import json
import random
import time

from langdetect import DetectorFactory, LangDetectException, detect_langs
from lingua import Language, LanguageDetectorBuilder

from common import COMP, REPO, RESULTS, save

DetectorFactory.seed = 0
LINGUA = LanguageDetectorBuilder.from_languages(
    Language.SOMALI, Language.SWAHILI, Language.ENGLISH, Language.ITALIAN, Language.ARABIC,
    Language.FRENCH, Language.SPANISH, Language.PORTUGUESE, Language.TURKISH,
    Language.INDONESIAN, Language.TAGALOG).build()


def ld(text):
    try:
        return detect_langs(text)[0].lang
    except LangDetectException:
        return "none"


def li(text):
    lang = LINGUA.detect_language_of(text)
    return lang.iso_code_639_1.name.lower() if lang else "none"


def prf(rows):
    tp = sum(1 for t, p in rows if t == "so" and p == "so")
    fp = sum(1 for t, p in rows if t != "so" and p == "so")
    fn = sum(1 for t, p in rows if t == "so" and p != "so")
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    return p, r, (2 * p * r / (p + r) if p + r else 0.0)


def boot(rows, n=500, seed=0):
    rng = random.Random(seed)
    f1s = sorted(prf([rows[rng.randrange(len(rows))] for _ in rows])[2] for _ in range(n))
    return round(f1s[int(0.025 * n)], 3), round(f1s[int(0.975 * n) - 1], 3)


def evaluate(name, data):
    out = {}
    for det_name, det in (("langdetect", ld), ("lingua", li)):
        t0 = time.time()
        rows = [(lab, det(text)) for text, lab in data]
        dt = time.time() - t0
        p, r, f1 = prf(rows)
        fp_by_lang = collections.Counter(t for t, pr in rows if pr == "so" and t != "so")
        acc = sum(1 for t, pr in rows if t == pr) / len(rows)
        res = {"n": len(rows), "somali_precision": round(p, 3), "somali_recall": round(r, 3),
               "somali_f1": round(f1, 3), "somali_f1_ci95": boot(rows), "accuracy": round(acc, 3),
               "false_somali_by_true_lang": dict(fp_by_lang), "docs_per_sec": round(len(rows) / dt)}
        if name == "flores":
            short = [(t, pr) for (text, t), (_, pr) in zip(data, rows) if len(text.split()) <= 7]
            res["somali_recall_1_7_words"] = round(prf(short)[1], 3)
            no_om = [(t, pr) for t, pr in rows if t != "om"]
            res["somali_precision_without_oromo"] = round(prf(no_om)[0], 3)
            res["somali_f1_without_oromo"] = round(prf(no_om)[2], 3)
        out[det_name] = res
        print(name, det_name, res, flush=True)
    return out


def main():
    their = [(json.loads(l)["text"], json.loads(l)["lang"]) for l in
             open(RESULTS / "their_lid_testset.jsonl", encoding="utf-8")]
    flores = [(json.loads(l)["text"], json.loads(l)["lang"]) for l in
              open(REPO / "paper/lid_benchmark/eval_all.jsonl", encoding="utf-8")]
    rust_their = json.load(open(RESULTS / "e3_lingua_theirset.json"))["backends"][0]
    rust_flores = json.load(open(REPO / "paper/lid_benchmark/lid_benchmark_all.json"))["backends"][0]
    out = {"their_testset": evaluate("their", their), "flores_plus": evaluate("flores", flores),
           "rust_pipeline_lingua": {
               "their_testset": {"recall": rust_their["overall_recall"], "precision": rust_their["overall_precision"]},
               "flores_plus": {"recall": rust_flores["overall_recall"], "precision": rust_flores["overall_precision"]}},
           "their_paper_reported": {"langdetect": 0.884, "glotlid_v3": 0.829, "fasttext_lid176": 0.140}}
    save("e3_lid.json", out)


if __name__ == "__main__":
    main()
