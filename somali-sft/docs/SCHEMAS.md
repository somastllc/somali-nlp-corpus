# Dataset Schemas

Schemas are JSON Schema Draft 2020-12 documents in `../schema/`. Shared definitions live
in `common.schema.json`; record types are `instruction_response.schema.json` and
`conversation.schema.json`.

Schema `$id` values use canonical GitHub repository URLs under
`https://github.com/somastllc/somali-nlp-corpus/blob/main/somali-sft/schema/`.

## Shared fields

| Field | Type | Requirement |
|---|---|---|
| `schema_version` | integer | Required; `1` |
| `schema_type` | enum | `instruction_response` or `conversation` |
| `id` | string | Required; unique stable ID |
| `task_category` | enum | Required taxonomy slug |
| `languages` | array of BCP-47 strings | Required; unique, at least one |
| `dialect` | enum | `maxaa_tiri`, `maay`, or `unknown` |
| `dialect_source` | enum | `authored`, `source_metadata`, `human_review`, `unknown` |
| `register` | enum | `standard`, `colloquial`, `mixed`, `unknown` |
| `register_source` | enum | `authored`, `source_metadata`, `human_review`, `unknown` |
| `provenance` | object | Required; origin, source, collection time, optional notes |
| `authoring_method` | enum | Required creation method |
| `license` | string | Required SPDX ID from the license registry |
| `attribution` | string | Required when source/license requires attribution |
| `translation` | object | Required for translated records |
| `verification` | object | Required verification state |
| `tags` | array of strings | Optional, unique, at most 20 |
| `meta` | object | Optional source-specific extension |

## Instruction-response records

Required fields unique to this type:

- `instruction`: non-empty instruction text.
- `input`: string input; may be empty.
- `output`: non-empty response text.
- `system`: optional non-empty system instruction.

## Conversation records

Required fields unique to this type:

- `messages`: array of `{role, content}` objects with roles `system`, `user`, or
  `assistant`.

Semantic rules enforced by Python validation:

- At least one user and one assistant message.
- Optional single system message only at the start.
- Roles alternate user/assistant after the optional system message.
- Final message is `assistant`.
- `multi_turn_conversation` requires at least two user/assistant exchanges.

## Provenance object

Required: `origin` (`original`, `third_party`, `translated`, `synthetic`), `source_id`,
and `collected_at` (RFC 3339 with timezone).

Optional: `source_url`, `source_record_id`, `contributor`, `notes`.

## Translation object

Required: `source_language`, `target_language`, `method` (`human`, `machine`, or
`human_post_edited_machine`), `source_license`, `derivative_license`, and `post_edited`.

Optional: `tool_or_model`, `notes`.

## Verification object

`status`: `unverified`, `automated_checked`, or `human_reviewed`.

When `human_reviewed`, `review_scope` (non-empty subset of `linguistic`, `factual`,
`response_quality`, `translation_quality`, `safety`) and `reviewed_at` are required.
Review metadata is rejected for non-human-reviewed statuses.
