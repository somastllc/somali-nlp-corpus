"""E1: tokenizer fertility on FLORES-200 Somali devtest (1,012 sentences), SomaliWeb v1 vs ours.

Steps (python -I e1_tokenizer.py <step>):
  published  fertility of the released tokenizers (theirs 16K, their HPLT-raw 16K, ours 48K, cl100k)
  train      train BPE with SomaliWeb v1's exact recipe (pipeline/06_structure_release.py:train_bpe)
             on (a) their train split and (b) a seeded sample of our corpus with the same number
             of words, at 16K and 48K; records containing a FLORES devtest sentence are left out
             of both training sets. Then fertility + paired bootstrap CI.
Fertility = total tokens / total whitespace words, exactly as their measure_fertility().
"""
from __future__ import annotations

import random
import re
import sys
import time

from tokenizers import Tokenizer
from tokenizers.decoders import ByteLevel as BLDec
from tokenizers.models import BPE
from tokenizers.pre_tokenizers import ByteLevel
from tokenizers.trainers import BpeTrainer

from common import (OUR_TOKENIZER, RESULTS, THEIRS, flores, iter_batches, norm_hash, our_files,
                    save, stable_unit, their_files)

TEST = flores("devtest")
SPLIT = re.compile(r"(?<=[.!?])\s+|\n+")
FLORES_KEYS = {norm_hash(s) for s in flores("devtest")} | {norm_hash(s) for s in flores("dev")}


def contaminated(text: str) -> bool:
    """True if the record, or one of its lines/sentences, is a FLORES dev/devtest sentence."""
    if norm_hash(text) in FLORES_KEYS:
        return True
    return any(norm_hash(p) in FLORES_KEYS for p in SPLIT.split(text) if len(p) > 20)


def per_sentence(encode) -> list[tuple[int, int]]:
    return [(len(encode(s)), len(s.split())) for s in TEST]


def fert(rows) -> float:
    return sum(t for t, _ in rows) / sum(w for _, w in rows)


def hf_encoder(path):
    tok = Tokenizer.from_file(str(path))
    return lambda s: tok.encode(s).ids


def published() -> None:
    import tiktoken
    cl = tiktoken.get_encoding("cl100k_base")
    encs = {
        "somaliweb_v1_16k (released)": hf_encoder(THEIRS / "tokenizer_somaliweb.json"),
        "hplt_raw_16k (their control, released)": hf_encoder(THEIRS / "tokenizer_hplt_raw.json"),
        "somali_nlp_corpus_48k (ours, released somali-bpe-v2)": hf_encoder(OUR_TOKENIZER),
        "gpt4_cl100k_base": cl.encode,
    }
    out = {"test_set": "FLORES-200/FLORES+ som_Latn devtest", "sentences": len(TEST)}
    for name, enc in encs.items():
        rows = per_sentence(enc)
        out[name] = {"tokens": sum(t for t, _ in rows), "words": sum(w for _, w in rows),
                     "fertility": round(fert(rows), 4)}
        print(name, out[name])
    save("e1_published.json", out)


def their_train_texts():
    for b in iter_batches(their_files(train_only=True), ["text"]):
        for t in b["text"]:
            if not contaminated(t):
                yield t


def count_words(gen) -> int:
    return sum(len(t.split()) for t in gen)


def our_sample_texts(rate: float):
    for b in iter_batches(our_files(), ["id", "text"]):
        for i, t in zip(b["id"], b["text"]):
            if stable_unit("sample0:" + i) < rate and not contaminated(t):
                yield t


def train(gen, vocab: int):
    # Identical to SomaliWeb v1 pipeline/06_structure_release.py:train_bpe
    tok = Tokenizer(BPE(unk_token="<unk>"))
    tok.pre_tokenizer = ByteLevel(add_prefix_space=True)
    tok.decoder = BLDec()
    trainer = BpeTrainer(vocab_size=vocab, special_tokens=["<unk>", "<bos>", "<eos>", "<pad>"],
                         initial_alphabet=ByteLevel.alphabet(), show_progress=False)
    tok.train_from_iterator(gen, trainer=trainer)
    return tok


def paired_bootstrap(a, b, n=1000, seed=0):
    """CI for fertility(a) - fertility(b), resampling sentences."""
    rng = random.Random(seed)
    k = len(a)
    diffs = []
    for _ in range(n):
        idx = [rng.randrange(k) for _ in range(k)]
        diffs.append(fert([a[i] for i in idx]) - fert([b[i] for i in idx]))
    diffs.sort()
    return round(diffs[int(0.025 * n)], 4), round(diffs[int(0.975 * n) - 1], 4)


def train_step() -> None:
    t0 = time.time()
    their_words = count_words(their_train_texts())
    our_words = sum(len(t.split()) for b in iter_batches(our_files(), ["text"]) for t in b["text"])
    rate = their_words / our_words
    sample_words = count_words(our_sample_texts(rate))
    contam = {"theirs_train": sum(1 for b in iter_batches(their_files(True), ["text"]) for t in b["text"] if contaminated(t)),
              "ours_all": sum(1 for b in iter_batches(our_files(), ["text"]) for t in b["text"] if contaminated(t))}
    print(f"words theirs={their_words:,} ours={our_words:,} rate={rate:.4f} sample={sample_words:,} contam={contam}", flush=True)
    out = {"their_train_words": their_words, "our_total_words": our_words, "sample_rate": rate,
           "our_sample_words": sample_words, "records_with_flores_sentence": contam, "runs": {}}
    for vocab in (16000, 48000):
        rows = {}
        for name, gen in (("somaliweb_v1", their_train_texts), ("somali_nlp_corpus", lambda: our_sample_texts(rate))):
            t1 = time.time()
            tok = train(gen(), vocab)
            tok.save(str(RESULTS / f"bpe_{name}_{vocab // 1000}k.json"))
            rows[name] = per_sentence(lambda s: tok.encode(s).ids)
            out["runs"][f"{name}_{vocab // 1000}k"] = {
                "tokens": sum(t for t, _ in rows[name]), "words": sum(w for _, w in rows[name]),
                "fertility": round(fert(rows[name]), 4), "train_seconds": round(time.time() - t1)}
            print(f"{name} {vocab}: {out['runs'][f'{name}_{vocab // 1000}k']}", flush=True)
        out["runs"][f"diff_ours_minus_theirs_{vocab // 1000}k_ci95"] = paired_bootstrap(
            rows["somali_nlp_corpus"], rows["somaliweb_v1"])
        save("e1_matched.json", out)
    out["elapsed_s"] = round(time.time() - t0)
    save("e1_matched.json", out)


if __name__ == "__main__":
    {"published": published, "train": train_step}[sys.argv[1]]()
