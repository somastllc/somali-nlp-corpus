# Instruction Category Taxonomy

The machine-readable taxonomy is in `../configs/taxonomy.json`.

| Slug | Primary task |
|---|---|
| `general_instruction_following` | General open-ended instructions |
| `question_answering` | Factual, contextual, and general QA |
| `multi_turn_conversation` | General multi-turn dialogue |
| `educational_explanation` | Teaching, definitions, and explanations |
| `reasoning_problem_solving` | Logical reasoning and structured problem solving |
| `mathematical_questions` | Arithmetic, algebra, word problems, and math explanations |
| `summarization` | Summaries and summary instructions |
| `reading_comprehension` | Questions grounded in supplied text |
| `somali_to_english_translation` | Somali→English translation |
| `english_to_somali_translation` | English→Somali translation |
| `writing_assistance` | Drafting, rewriting, editing, and content generation |
| `grammar_correction` | Orthography, grammar, punctuation, and clarity correction |
| `text_classification` | Labeling, sentiment, topic, intent, and related tasks |
| `information_extraction` | Entity extraction, NER, and structured extraction |
| `programming_technical_explanation` | Programming and technical explanations |
| `responsible_ai_safety` | Safety guidance, refusals, and responsible AI |

## Boundary rules

- `task_category` describes the primary task; `schema_type` describes the record shape.
- Multi-turn variants of a specific task retain that task's category and use the
  conversation schema.
- `multi_turn_conversation` is only for general dialogue not primarily another task, and
  must use the conversation schema with at least two exchanges.
- Translation categories require translation metadata and matching language direction.
- Taxonomy changes should be versioned through `configs/taxonomy.json` and reviewed before
  dataset exports are regenerated.
