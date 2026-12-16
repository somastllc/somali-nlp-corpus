"""E5: records that contain a FLORES-200 dev/devtest Somali sentence, by source (same rule as e1)."""
import collections
from common import iter_batches, our_files, save, their_files
from e1_tokenizer import contaminated
out = {}
for name, files in (("somaliweb_v1", their_files()), ("somali_nlp_corpus", our_files())):
    c = collections.Counter()
    for b in iter_batches(files, ["text", "source"]):
        for t, s in zip(b["text"], b["source"]):
            if contaminated(t):
                c[s] += 1
    out[name] = {"total": sum(c.values()), "by_source": dict(c.most_common())}
    print(name, out[name], flush=True)
save("e5_flores_contamination.json", out)
