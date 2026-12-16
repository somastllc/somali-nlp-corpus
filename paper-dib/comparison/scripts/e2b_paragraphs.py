"""E2b: which paragraphs are judged non-Somali, by source, under two judges (langdetect, lingua).
Seeded sample of 4,000 document records per corpus (same hash rule as e2_audit, different salt)."""
import collections, json, sys
from langdetect import DetectorFactory, LangDetectException, detect
from lingua import Language, LanguageDetectorBuilder
from common import SENTENCE_SOURCES, iter_batches, our_files, save, stable_unit, their_files
DetectorFactory.seed = 0
LI = LanguageDetectorBuilder.from_all_languages().build()
def ld(p):
    try: return detect(p)
    except LangDetectException: return "none"
def li(p):
    l = LI.detect_language_of(p); return l.iso_code_639_1.name.lower() if l else "none"
def run(files, n_doc, k=4000):
    agg = collections.defaultdict(collections.Counter); langs = {"ld": collections.Counter(), "li": collections.Counter()}; ex = []
    for b in iter_batches(files, ["id", "text", "source"]):
        for i, t, s in zip(b["id"], b["text"], b["source"]):
            if s in SENTENCE_SOURCES or stable_unit("para1:" + i) >= k / n_doc: continue
            for p in t.split("\n"):
                if len(p.strip()) < 20: continue
                a, c = ld(p), li(p)
                for key in (s, "ALL"):
                    agg[key]["chars"] += len(p); agg[key]["ld_bad"] += len(p) * (a != "so"); agg[key]["li_bad"] += len(p) * (c != "so")
                    agg[key]["both_bad"] += len(p) * (a != "so" and c != "so")
                if a != "so": langs["ld"][a] += len(p)
                if c != "so": langs["li"][c] += len(p)
                if a != "so" and c != "so" and len(ex) < 12 and len(p) > 80: ex.append((s, a, c, p[:160]))
    res = {s: {"chars": v["chars"], "langdetect_non_so": round(v["ld_bad"] / v["chars"], 4), "lingua_non_so": round(v["li_bad"] / v["chars"], 4), "both_non_so": round(v["both_bad"] / v["chars"], 4)} for s, v in agg.items()}
    return {"by_source": res, "top_langs_langdetect": langs["ld"].most_common(8), "top_langs_lingua": langs["li"].most_common(8), "examples": ex}
out = {"somaliweb_v1": run(their_files(), 819322), "somali_nlp_corpus": run(our_files(), 3700654)}
examples = {k: v.pop("examples") for k, v in out.items()}  # raw text excerpts: kept local, not published
save("e2b_paragraphs_examples.local.json", examples)
save("e2b_paragraphs.json", out)
for k, v in out.items():
    print(k); [print(" ", s, r) for s, r in sorted(v["by_source"].items(), key=lambda x: -x[1]["chars"])]
    print("  ld", v["top_langs_langdetect"]); print("  li", v["top_langs_lingua"])
