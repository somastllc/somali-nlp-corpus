# Comparison with SomaliWeb v1

Scripts that measure release 1.0.0 of the Somali NLP Corpus and SomaliWeb v1
(Hugging Face `khaledyusuf44/somaliweb-v1`, revision `9af60e94`) with the same
code. They produce the figures in the section "Comparison with SomaliWeb v1"
of the data paper (Table 6). Only SomaliWeb v1's released data and tokenizer
files are read; none of its code is run.

## Inputs

| Input | Default location | Override |
|---|---|---|
| Somali NLP Corpus v1.0.0 Parquet files (`open/`, `non-commercial/`) | `paper/audit/data/data` | `SOMALI_NLP_DATA` |
| SomaliWeb v1 dataset files (`hf/`) and raw HPLT 2.0 `som_Latn` (`hplt_raw/som_Latn/`) | `../somaliweb-v1-ext` next to this repository | `SOMALIWEB_DIR` |
| FLORES+ Somali `dev/` and `devtest/` | `paper/lid_benchmark/data` | `FLORES_DIR` |
| Corpus tokenizer | `tokenizer/somali-bpe-v2.json` | |

The 200-sentence language-identification test set of SomaliWeb v1 is
defined in its repository (`phase0_scripts/lid_benchmark.py`, MIT licence);
`e3_lid.py` reads it from `results/their_lid_testset.jsonl`, which is not
redistributed here.

## Environment

Python 3.12 with `tokenizers==0.23.3`, `ftfy==6.1.3`, `langdetect==1.0.9`,
`lingua-language-detector==2.2.0`, `tiktoken==0.7.0`, `pyarrow==26.0.1`,
`numpy==2.5.5`, `huggingface-hub==2.7.0`. Run the scripts from
`paper-dib/comparison` as `python -E -s scripts/<name>.py`.

## Experiments

| Script | Measures | Output |
|---|---|---|
| `e1_tokenizer.py published` | Tokens per word of the released tokenizers on FLORES+ devtest | `results/e1_published.json` |
| `e1_tokenizer.py train` | BPE-16K and BPE-48K trained with the SomaliWeb v1 recipe on equal word budgets of each corpus; paired bootstrap (1,000 resamples) | `results/e1_matched.json` |
| `e2_audit.py` | Exact duplicates, U+FFFD, e-mail, URL, phone, HTML and boilerplate counts over every record; ftfy samples | `results/e2_audit.json` |
| `e2b_paragraphs.py` | Non-Somali paragraphs by source (langdetect and lingua) | `results/e2b_paragraphs.json` |
| `e2c_ftfy_breakdown.py` | Which ftfy fix changes raw HPLT text | `results/e2c_ftfy_breakdown.json` |
| `e3_lid.py` | langdetect and lingua on the SomaliWeb v1 test set and FLORES+ | `results/e3_lid.json` |
| `e4_overlap.py [batches]` | MinHash near duplicates within and across the corpora (word 3-grams, 64 hashes, 16×4 bands, Jaccard ≥ 0.80) | `results/e4_overlap.json` |
| `e5_flores_contamination.py` | Records that contain a FLORES+ Somali sentence | `results/e5_flores_contamination.json` |

Trained tokenizers (`results/bpe_*.json`) are written by `e1_tokenizer.py train`
and are not tracked.
