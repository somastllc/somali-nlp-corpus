"""E2c: which ftfy fix makes ftfy.fix_text change raw HPLT 2.0 som_Latn documents.
Same seeded ~100,000-document sample as e2_audit. Each fix is switched on alone (ftfy 6.1.3)."""
import collections
import ftfy, pyarrow.parquet as pq
from ftfy import TextFixerConfig
from common import HPLT_RAW, iter_batches, norm_hash, save, stable_unit
FIXES = ["unescape_html", "remove_terminal_escapes", "fix_encoding", "restore_byte_a0", "replace_lossy_sequences",
         "decode_inconsistent_utf8", "fix_c1_controls", "fix_latin_ligatures", "fix_character_width",
         "uncurl_quotes", "fix_line_breaks", "fix_surrogates", "remove_control_chars", "normalization"]
OFF = {f: False for f in FIXES}; OFF["normalization"] = None; OFF["explain"] = False
files = sorted(HPLT_RAW.glob("*.parquet")); n = sum(pq.ParquetFile(f).metadata.num_rows for f in files)
c = collections.Counter(); total = changed = only_quotes = 0
for b in iter_batches(files, ["text"]):
    for t in b["text"]:
        if stable_unit("audit0:" + norm_hash(t)) >= 100_000 / n: continue
        total += 1
        if ftfy.fix_text(t) == t: continue
        changed += 1
        hit = []
        for f in FIXES:
            cfg = dict(OFF); cfg[f] = "NFC" if f == "normalization" else True
            if ftfy.fix_text(t, TextFixerConfig(**cfg)) != t: c[f] += 1; hit.append(f)
        only_quotes += hit == ["uncurl_quotes"]
out = {"sample_docs": total, "fix_text_changed": changed, "changed_by_each_fix_alone": dict(c.most_common()),
       "changed_only_by_uncurl_quotes": only_quotes}
print(out); save("e2c_ftfy_breakdown.json", out)
