# Prompt-trimming analysis: Copilot client preambles

Subtask 2 of epic [#150](https://github.com/ggeorgovassilis/llm-gauze/issues/150),
implementing [#152](https://github.com/ggeorgovassilis/llm-gauze/issues/152)
and extended by [#171](https://github.com/ggeorgovassilis/llm-gauze/issues/171)
for the agent-mode preamble. The companion starter set is
[`config/prompt_rules.example.json`](../config/prompt_rules.example.json); the
synthetic request fixtures are
[`tests/fixtures/copilot_request_body.json`](../tests/fixtures/copilot_request_body.json)
(chat/Ask) and
[`tests/fixtures/copilot_agent_request_body.json`](../tests/fixtures/copilot_agent_request_body.json)
(agent mode).

## Summary

The dated corpus contains **11,152 forwarded requests** across **32 files** and
**142 conversations** (12,962 recorded exchanges; retries and passes of the same
request are counted once). Requests split by `x-initiator`: **6,730 `user`**
(chat/Ask) and **4,408 `agent`**. The two shapes coexist under the same client
versions; the agent shape carries a different system preamble with no
`<instructions>`, `<toolUseInstructions>` or `<outputFormatting>` blocks.

The committed example set now has **five conservative, system-only rules**: the
class-agnostic identity rule, the two original chat formatting rules, and two
agent formatting rules. On the current corpus they save a median **98 content
characters per `user` request** and **138 content characters per `agent`
request**, and are idempotent on the full corpus and on both synthetic fixtures.
The identity rule now matches **100% of both classes**; previously it matched
0% of agent requests.

The result is deliberately modest: the corpus contains no trim/no-trim pairs, so
the effect on answer quality and tool calling is **not measured**. Every
tool-, safety-, environment- and task-linked block is therefore kept, and the
rule set is opt-in, default-off, and intended to be run in dry-run mode first
(#153).

## Reproducibility

The analysis is a bounded, read-only script over the local corpus. The exact
command is:

```bash
./scripts/analyse-prompt-preambles --data-dir data
```

It prints one JSON document. The tables in this document quote that output; all
sizes are **characters**, never bytes or tokens. The script excludes the live,
still-growing `data/records.jsonl`; only the dated `records-*.jsonl` files are
analysed.

The existing `scripts/analyse-records` / `source/app/analysis/` toolkit answers
record-level questions (filters, projections and its four digests) but does not
expose per-message block sizes, deduplicate retries by `request_id`, or measure
rule matches and savings. The analysis script is a bounded, stdlib-only,
read-only extension for that gap; it imports no gateway code and changes no
production module.

Definitions used by the script and below:

| Term | Definition |
| --- | --- |
| request | One unique `request_id`. Retry/pass records of the same request count once. |
| turn | A request whose message list contains at least one `user` message. A request-level unit, not a count of individual `user` messages. |
| verbatim recurrence | Share of occurrences whose text is identical after normalising session-scoped ids. |
| preamble | System content plus the environment, workspace, date and reminder blocks. It excludes the user's `userRequest` and conversation history. |
| preamble share before | Pre-trim preamble characters divided by the original serialised request body. |
| preamble share after | Post-trim preamble characters divided by the *trimmed* serialised request body. |
| stable prefix | Longest common prefix of concatenated message contents for consecutive requests in one conversation (`x-interaction-id`). |
| global prefix | Longest common prefix of concatenated message contents across every request in the corpus. |
| missing request body | A record whose `request_body` is absent, `null`, or not a string. Such records are excluded from body-size statistics and counted per file and in `corpus.totals` as `missing_request_body`. |

## Corpus manifest (2026-10 baseline)

This is the [#152](https://github.com/ggeorgovassilis/llm-gauze/issues/152)
capture whose manifest the original baseline quotes. The
[#171](https://github.com/ggeorgovassilis/llm-gauze/issues/171) per-class
baseline uses the current dated corpus (32 files, 11,152 unique requests); run
the command to reproduce its manifest and hashes.

The stakeholder's floor is at least 100 forwarded requests over at least three
files, each containing a user turn. The corpus clears it: 2,084 requests over
five files, each with at least one turn. The script reports this as
`corpus.sample_floor` with `minimum_requests`, `minimum_files` and
`minimum_turns_per_file`; `met` is true only when all three hold.

| File | Bytes | SHA-256 | Records | Requests | Requests with a user message | Conversations |
| --- | ---: | --- | ---: | ---: | ---: | ---: |
| `records-20261021-175741.jsonl` | 27,120,149 | `c74639e82990481d4792b8cbf10f71022cf1d99d20bf01f74d91c2c7e3997cd4` | 1,292 | 1,198 | 1,198 | 5 |
| `records-20261022-040049.jsonl` | 3,377,922 | `dbe5be0675e388328934bbd6302a9387f68ccf59ff134eea8c303ccec6812cd7` | 175 | 165 | 165 | 4 |
| `records-20261023-095318.jsonl` | 13,242,367 | `f8e6731ff13cf69b8a776b3fd8e438c279115d55d23b371a5b6ff6b3f5ca1969` | 715 | 709 | 709 | 2 |
| `records-20261026-042400.jsonl` | 463,737 | `bf4c4006d8ecfa4e3a0d8e08d5505d4568f961e868ef86ff8d7a07f5e4bbaace` | 5 | 1 | 1 | 1 |
| `records-20261026-051313.jsonl` | 1,067,201 | `18fa07ad247da0e1d4711e9a06f82989fb3bd8a0ade0ee3a8effabd2c70c866d` | 11 | 11 | 11 | 1 |
| **Total** | **45,271,376** | | **2,198** | **2,084** | **2,084** | **13** |

`Requests with a user message` is the script's `turns`: the number of unique
requests whose message list contains at least one `user` message. It equals
`Requests` here because every request carries one, and it is the per-file
evidence for the sample floor. It is not a count of individual `user` messages:
each body carries its environment/workspace and context/reminder wrappers as
`user` messages, and history repeats earlier `user` messages across requests.
`data/records.jsonl` was excluded as the live file specified in the ticket.
`corrupt_lines` is zero for every file. Records with no forwarded
`request_body` (the key absent, `null`, or not a string) are excluded from the
body-size statistics rather than counted as a zero-length body, and are reported
per file and in the totals as `missing_request_body`.

## Request composition (2026-10 baseline)

| Measure | Median | p95 |
| --- | ---: | ---: |
| Request body characters | 13,944 | 26,563 |
| Message content characters | 7,822.5 | 10,665 |
| System message characters | 6,654 | 7,137 |
| Tool-schema characters | 4,605 | 9,517 |
| Preamble characters | 6,952 | 7,435 |
| `userRequest` characters | 65 | 1,895 |
| Conversation-history characters | 494 | 2,518 |
| Preamble share of request body | 49.82% | 58.08% |
| System share of message content | 85.08% | 94.79% |
| System share of request body | 47.69% | 55.59% |

The preamble is not a small tail: at the median it is half of the forwarded
body. The tool schemas are the other large fixed cost, but #153 only rewrites
`messages[*].content`, so this analysis does not propose tool-schema rules.

## Taxonomy (chat/Ask)

Each row is a recurring block. Frequency is the number of unique requests that
contain the block; sizes are per occurrence. "Variants" counts distinct texts
after normalising session-scoped ids; "dominant" is the share of the most
common variant. A high dominant share means the block recurs verbatim across
turns; a low one means the block carries the turn's own content. The
`conversation.history` row is the exception: it has no fixed boundary, so
"variants" and "dominant" count distinct history *sizes* in characters rather
than distinct texts.

| Block | Role / position | Requests | Median chars | p95 chars | Variants / dominant | Purpose |
| --- | --- | ---: | ---: | ---: | --- | --- |
| `system.identity` | system, before `<instructions>` | 2,084 (100%) | 559 | 559 | 1 / 100% | Agent identity, self-description, content policy and tone. |
| `system.instructions` | system, base `<instructions>` | 2,084 (100%) | 1,806 | 1,806 | 3 / 97.6% | Base coding-agent planning and tool-use behaviour. |
| `system.tool_use` | system, `<toolUseInstructions>` | 2,084 (100%) | 1,344 | 1,344 | 3 / 97.6% | Tool-call schema, parallelism and path rules. |
| `system.output_formatting` | system, `<outputFormatting>` | 2,084 (100%) | 575 | 575 | 1 / 100% | Markdown/KaTeX/Mermaid presentation rules. |
| `system.output_formatting.example` | system, nested `<example>` | 2,084 (100%) | 194 | 194 | 1 / 100% | Illustrative output snippets. |
| `system.agents_catalog` | system, `<instructions><agents>` | 313 (15.0%) | 550 | 726 | 2 / 54.6% | Available subagents and their descriptions. |
| `system.skills_catalog` | system, `<instructions><skills>` | 50 (2.4%) | 4,016 | 4,016 | 2 / 76.0% | Available skills and their file locations. |
| `system.mode_instructions` | system, `<modeInstructions>` | 2,072 (99.4%) | 1,948 | 1,948 | 6 / 82.8% | Active mode's workflow and tool sequence. |
| `system.completion_instruction` | system, untagged tail | 61 (2.9%) | 307 | 307 | 1 / 100% | Instruction to call the terminal task-completion tool. |
| `system.template_variables` | system, untagged tail | 2,084 (100%) | 418 | 418 | 1 / 100% | Per-session template variables for placeholder substitution. |
| `user.environment` | user message 1 | 2,084 (100%) | 70 | 70 | 1 / 100% | Operating-system context. |
| `user.workspace` | user message 1 | 2,084 (100%) | 129 | 129 | 3 / 97.7% | Workspace folder context. |
| `user.context` | user message 2 | 2,084 (100%) | 52 | 52 | 3 / 65.4% | Current-date context. |
| `user.reminder` | user message 2 | 2,084 (100%) | 47 | 47 | 2 / 97.7% | User reminder instructions (empty in the dominant variant). |
| `user.request` | user message 2 | 2,084 (100%) | 65 | 1,895 | 410 / 9.1% | The user's task and attached context. |
| `user.editor_context` | user message 2/3 | 22 (1.1%) | 132 | 132 | 2 / 59.1% | Editor selection/context. |
| `request.tools` | request key `tools` | 2,084 (100%) | 4,605 | 9,517 | 7 / 82.3% | Tool JSON schemas sent alongside the messages. |
| `conversation.history` | assistant/tool/user messages after the preamble | 2,084 (100%) | 494 | 2,518 | 674 / 19.8% | Prior turn history; not a preamble block. |

The six `modeInstructions` variants correspond to different configured modes.
Their tool-call rates are 50.0%, 66.7%, 68.2%, 80.6%, 97.2% and 97.8%; the 11
requests without a mode block are 100%. The aggregate is 81.1%. That is evidence
that mode text drives tool use, not decoration.

## Decisions (chat/Ask)

| Block | Decision | Rationale | Risk if trimmed |
| --- | --- | --- | --- |
| `system.identity` | **Replace** | Fixed identity/policy/tone text. It is not referenced by a tool schema and does not name a tool. The compact rewrite keeps identity and every policy clause. | Identity/style drift and a changed refusal wording. No observed tool-call dependency; opt-in and dry-run first. |
| `system.instructions` | **Keep** | Directs planning and repeated tool use. There is no ablation evidence that a shorter version preserves behaviour. | Lower tool-call rate or worse task decomposition. |
| `system.tool_use` | **Keep** | Directly governs argument shape, parallel calls and paths. | Malformed or missing tool calls. |
| `system.output_formatting` | **Replace** | Presentation only; the verbose tail can be expressed compactly. | Formatting/math/diagram style drift. |
| `system.output_formatting.example` | **Discard** | Illustrative snippets only; no task or tool instruction. | Minor formatting style change. |
| `system.agents_catalog` | **Keep** | Subagent names/descriptions are needed to select and invoke them; 313 requests carry the block. | Subagent routing loses names or descriptions. |
| `system.skills_catalog` | **Keep** | Skills and their file locations are needed for discovery; 50 requests carry the block. | Skills are not found or used. |
| `system.mode_instructions` | **Keep** | Defines the active workflow and tool sequence; present in 99.4% of requests and linked to the mode-specific tool-call rates above. | The workflow/tool sequence breaks. |
| `system.completion_instruction` | **Keep** | Explicit terminal tool instruction; removing it can stop the agent signalling completion. | The agent never calls the completion tool. |
| `system.template_variables` | **Keep** | Supplies values for `{{...}}` placeholders. The per-session log value is the only session-varying token in the system message; dropping it can break a skill that references it. | A skill/instruction loses a placeholder value. |
| `user.environment` | **Keep** | 70 characters; informs OS-specific commands. | Minor command portability. |
| `user.workspace` | **Keep** | 129 characters; names the workspace root. | Path confusion. |
| `user.context` | **Keep** | 52 characters; supplies the current date. | Date-dependent answers. |
| `user.reminder` | **Keep** | 47 characters and empty in 97.7% of requests; the 2.3% long variant is user-authored content. | Losing a user reminder. |
| `user.request` | **Keep** | The actual task and attachments. This is never a trimming target. | The task is lost. |
| `user.editor_context` | **Keep** | Rare (1.1%) but carries the user's editor selection. | Loss of selection context. |
| `request.tools` | **Keep** | Tool JSON schemas; #153 only rewrites message content, so they are out of scope. | Tools cannot be called correctly. |
| `conversation.history` | **Keep** | Out of scope; the existing `MessageOverflowGuard` bounds oversized tool results. | Loss of conversation state. |

Conservative default applied: `system.instructions`, `system.tool_use`, the agent
and skill catalogues, mode instructions, the completion instruction, the
template values and all tool schemas are kept because their purpose is
established and no trim experiment shows the change is safe.

## Agent-mode preamble (`x-initiator: agent`)

The chat/Ask shape (`x-initiator: user`) and the agent-mode shape
(`x-initiator: agent`) coexist under the same client versions. The uncovered
class first appears on 2026-10-26 under 0.71.0, and 0.76.0 (current) emits
both.

| `GitHubCopilotChat` | `x-initiator: user` (covered shape) | `x-initiator: agent` (uncovered shape) |
| --- | ---: | ---: |
| 0.70.0 | 2,072 | 0 |
| 0.71.0 | 2,553 | 547 |
| 0.72.0 | 866 | 1,623 |
| 0.74.0 | 73 | 2,030 |
| 0.76.0 | 1,188 | 304 |

The agent system prompt has no `<instructions>`, `<toolUseInstructions>` or
`<outputFormatting>` blocks. It reduces to a stable common prefix: the first
seven lines (policy/formatting, median 454 chars) are shared with every agent
request. The remaining recurring tagged blocks are:

| Block | Requests | Median chars | Purpose |
| --- | ---: | ---: | --- |
| `system.identity` (first seven lines) | 4,408 (100%) | 454 | Policy/formatting prefix before the agent preamble body. |
| `environment_context` | 3,890 (86.3%) | 544 | Task-specific working directory, git repository, OS and available tools. |
| `tool_calling` | 3,519 (78.1%) | 781 | Background-agent and parallelism guidance. |
| `prohibited_actions` | 3,202 (71.0%) | 1,020 | Security/privacy prohibitions. |
| `tools` | 2,050 (45.5%) | 2,336 | Tool-use, delegation, skill, SQL and completion guidance. |
| `system.tools.example` | nested `<example>` inside `tools` | 165 (3.7%) | 668 | Illustrative snippets inside the tool-use block. |
| `code_change_instructions` | 688 (15.3%) | 1,447 | Code-change, lint/build/test and style rules. |
| `environment_limitations` | 688 (15.3%) | 1,066 | Non-sandboxed environment warning. |
| `file_folder_and_symbol_links` | 688 (15.3%) | 1,117 | Markdown link formatting for files, folders and symbols. |
| `github_reference_formatting` | 688 (15.3%) | 554 | `owner/repo#number` reference formatting. |
| `task_completion` | 688 (15.3%) | 463 | When and how to signal task completion. |
| `system_notifications` | 688 (15.3%) | 424 | Runtime notification handling. |
| `tips_and_tricks` | 688 (15.3%) | 344 | Workflow tips. |
| `session_context` | 688 (15.3%) | 296 | Session artifact folder. |

Except for `system.tools.example` (165 agent requests, measured by the committed
command), the frequencies above are the ticket's recorded-traffic counts; the
committed command reports the current dated corpus as 4,408 agent requests (see
[Re-validation](#re-validation)).

| Block | Decision | Rationale | Risk if trimmed |
| --- | --- | --- | --- |
| `system.identity` (first seven lines) | **Replace** | Fixed policy/formatting text shared by every agent request; names no tool. The class-agnostic identity rule rewrites it exactly as chat. | Policy/formatting wording drift; opt-in and dry-run first. |
| `environment_context` | **Keep** | Task-specific working directory, repository and OS; needed for correct paths and commands. | Wrong paths or OS commands. |
| `tool_calling` | **Keep** | Governs background-agent and parallelism behaviour. | Weaker parallel tool use. |
| `prohibited_actions` | **Keep** | Security/privacy policy. | Unsafe behaviour. |
| `tools` | **Keep** | Tool-use, delegation and completion guidance; tool-linked. | Malformed tool calls or wrong delegation. |
| `system.tools.example` | **Discard** | Illustrative snippets only; no tool or task instruction. Same decision as the chat `system.output_formatting.example`. | Minor formatting style change. |
| `code_change_instructions` | **Keep** | Directs code edits and validation. | Weaker edit quality. |
| `environment_limitations` | **Keep** | Non-sandboxed environment warning and contains `prohibited_actions`. | Unsafe assumptions about isolation. |
| `file_folder_and_symbol_links` | **Replace** | Presentation-only link formatting; the compact instruction keeps the rule. | Minor link-formatting drift. |
| `github_reference_formatting` | **Replace** | Presentation-only reference formatting; the compact instruction keeps the rule. | Minor reference-formatting drift. |
| `task_completion` | **Keep** | Completion-tool signal. | The agent never signals completion. |
| `system_notifications` | **Keep** | Runtime notification handling. | Mis-handled notifications. |
| `tips_and_tricks` | **Keep** | Workflow tips whose purpose is established; no ablation evidence. | Minor workflow drift. |
| `session_context` | **Keep** | Session artifact folder path. | Lost session artifacts. |

Conservative default applied: only the shared seven-line prefix, the two
presentation-only formatting blocks, and illustrative `<example>` snippets
inside kept blocks are trimmed. Every tool-, safety-, environment- and
task-linked block is otherwise kept; the illustrative-example exception mirrors
the chat `system.output_formatting.example` decision.

## Starter rule set

The shipped example has five rules. All are system-only, as required by #153's
safety invariants. The patterns are structural (tag/line anchors plus one
idempotence sentinel that references the rule's own replacement, never client
prose); they intentionally stop matching if the client changes the structure,
which is what #154 detects.

| Rule id | Decision | Evidence class | Action | user match rate | user median saved / match | agent match rate | agent median saved / match |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: |
| `replace-identity-policy` | Replace | `system.identity` | `sub` | 6,730 / 6,730 (100%) | 98 chars | 4,408 / 4,408 (100%) | 138 chars |
| `compact-output-formatting-tail` | Replace | `system.output_formatting` | `sub` | 3,053 / 6,730 (45.4%) | 115 chars | 0 / 4,408 (0%) | — |
| `discard-output-formatting-example` | Discard | `system.output_formatting.example` | `sub` | 3,064 / 6,730 (45.5%) | 195 chars | 165 / 4,408 (3.7%) | 668 chars |
| `compact-file-folder-symbol-links` | Replace | `system.file_folder_and_symbol_links` | `sub` | 0 / 6,730 (0%) | — | 589 / 4,408 (13.4%) | 999 chars |
| `compact-github-reference-formatting` | Replace | `system.github_reference_formatting` | `sub` | 0 / 6,730 (0%) | — | 589 / 4,408 (13.4%) | 499 chars |

Patterns:

| Rule id | Structural pattern | What it does |
| --- | --- | --- |
| `replace-identity-policy` | `\A(?!You are GitHub Copilot)(?:[^\n]*\n){7}` | Replaces the first seven lines on both shapes; the negative lookahead for the rule's own replacement keeps it idempotent. |
| `compact-output-formatting-tail` | `(?<=</example>)\n[\s\S]{150,}?(?=</outputFormatting>)` | Replaces the verbose formatting tail after the example; leaves the Markdown instruction before the example intact. |
| `discard-output-formatting-example` | `<example>[\s\S]*?</example>\n?` | Removes illustrative example blocks. |
| `compact-file-folder-symbol-links` | `<file_folder_and_symbol_links>[\s\S]*?</file_folder_and_symbol_links>\n?` | Replaces the presentation-only link block with a compact untagged instruction. |
| `compact-github-reference-formatting` | `<github_reference_formatting>[\s\S]*?</github_reference_formatting>\n?` | Replaces the presentation-only reference block with a compact untagged instruction. |

Rule order matters: the formatting-tail rule runs before the example is removed.
After that removal its look-behind no longer matches. The tail rule also has a
150-character floor, so its 94-character replacement cannot re-match it. The
identity rule's negative lookahead fails on its own output (the output starts
with `You are GitHub Copilot`). The two agent formatting rules replace a tagged
block with untagged original wording, so their patterns have nothing left to
match. Each rule is therefore a no-op on its own output, as well as on the full
set, on both the chat and agent fixtures. The script reports
`idempotent: true` and `non_idempotent_requests: 0`; the test suite checks the
same property against both synthetic fixtures.

The engine field names follow #153's sketch: `when.role`,
`when.content_regex`, optional `when.min_chars`, and
`then.action` with `then.replacement` for `sub` (and `then.content` /
`then.chars` for the other actions). The extra `evidence_class`, `decision` and
`match_rate` keys are analysis metadata for this ticket and for the #154
baseline; an engine that ignores unknown metadata keys is sufficient.

The two committed example files use different identity-rule patterns because
their replacements differ. `config/prompt_rules.example.json` rewrites the first
seven lines to a compact identity, so it guards idempotence with a negative
lookahead for that replacement (`\A(?!You are GitHub Copilot)…`).
`config/prompt_rules.vscode.example.json` drops the first seven lines entirely,
so it guards idempotence with a positive lookahead for the first line of each
shape's remainder (`\A(?:[^\n]*\n){7}(?=<instructions>|Use KaTeX)`). Both are
class-agnostic, idempotent and tested; the table above shows the example set's
canonical pattern.

## Measured saving

Applying the committed example set to every unique request in the current dated
corpus (11,152 requests: 6,730 `user`, 4,408 `agent`, 14 `other`):

| Class | Requests | Changed | Median content saved | p95 content saved | Median share of request body | Median share of message content |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `user` | 6,730 | 6,730 | 98 chars | 553 chars | 3.78% | 2.81% |
| `agent` | 4,408 | 4,408 | 138 chars | 1,636 chars | 0.99% | 1.77% |
| `other` | 14 | 0 | 0 chars | 0 chars | 0% | 0% |
| **All** | 11,152 | 11,138 | 138 chars | 1,636 chars | 2.65% | 2.35% |

* Total content saved: **3,710,308 characters** (sum of the five per-rule
  totals).
* `saving.idempotent` is `true`; `saving.non_idempotent_requests` is `0`.
* `rule_validation.errors` is empty and `rule_validation.rules` is 5.
* Per-request-class rule rates and median savings are in
  [Starter rule set](#starter-rule-set) and in the report's `request_classes`
  and each rule's `by_class` field.

The saving is intentionally concentrated in blocks whose removal cannot affect
tool selection: the shared policy/formatting prefix and two presentation-only
agent blocks. The larger tool-linked and safety-linked blocks remain, so this
set is a safe starter baseline rather than an aggressive context reduction.

### Chat/Ask unchanged (December operator set)

Reproduce with the committed command against a directory containing only the
eight December dated files, using the tracked operator set
(`config/prompt_rules.vscode.example.json`, byte-identical to the gitignored
`config/prompt_rules.json`):

```bash
./scripts/analyse-prompt-preambles --data-dir <december-only-dir> \
  --rules config/prompt_rules.vscode.example.json
```

The report's `recorded_trimming.by_class.user` reads the `prompt_trim` entries
on the forwarded records (which are already post-trim in this corpus) rather
than re-applying rules:

* **1,176 matched user requests**; `rule_sequences` shows every one applies the
  same four rules in order (`replace-identity-policy`,
  `compact-general-instructions`, `compact-tool-use-instructions`,
  `replace-output-formatting`).
* System message median **16,716 → 12,440 characters** (`system_chars_before`
  and `system_chars_after`), i.e. a median `chars_saved` of **4,276 characters**.
* Forwarded-body verification (`forwarded_body_verification`):
  `replacements_present` and `original_prose_absent` are both **1,176 / 1,176**
  with `failures: 0` — every non-empty compact replacement is present in the
  forwarded body and no matched rule still matches it, so the original prose
  (`You are a highly sophisticated…`, `If the user is requesting a code sample…`,
  `Use proper Markdown formatting…`) does not leak through.

This is the same figure the ticket quotes. The example-set `user` median of
98 chars in [Measured saving](#measured-saving) is a different metric: it is the
full-corpus example-set median across all 6,730 user requests, not the December
operator-set matched-request median.

## Open questions

**JSON or YAML?** JSON, using the standard library. YAML would require a newly
pinned dependency and parser for no measured benefit, and #153 already specifies
stdlib JSON. If an operator later needs YAML, that should be a separate ticket
with a pinned dependency and its own tests.

**`sub` backreferences?** Yes, assumed available: the action should be
implemented with `re.sub`, so backreferences work. The starter set does not need
one; this is an engine requirement for #153, not a corpus finding, and should be
covered by a #153 test.

**Default enabled?** No. The example set remains opt-in and
`PROMPT_TRIM_ENABLED` defaults to false. The saving is real, but the quality
effect of the identity rewrite is not measured; dry-run is the safe first step.

**Which blocks measurably break tool calling when trimmed, with evidence?**
None were measured. The corpus has no trim/no-trim pairs, so no block can be
shown causally to break tool calling. The evidence of dependency is structural
and quantitative: 100% of requests carry tool schemas, 81.1% of delivered
responses are tool calls, 79.6% of requests carry tool calls in their history,
and the mode/agent/completion blocks name the tools used. Every tool-linked
block is therefore kept, with one narrow exception: illustrative `<example>`
snippets inside a kept block are presentation-only and are discarded, exactly
as the chat `system.output_formatting.example` is. The five shipped rules touch
only identity/policy, output formatting, and illustrative example snippets;
none is referenced by a tool schema or the tool-use policy. Any future rule that
touches a non-illustrative tool-linked block must be validated with the #153
dry-run and an A/B run before shipping.

## Privacy

* The corpus lives under the gitignored `data/` directory; the live
  `data/records.jsonl` is excluded from the analysis and from the manifest.
* The analysis command emits aggregates, sizes and hashes only. It never writes
  prompt text, headers or bodies to stdout.
* This document contains no verbatim client prompt text. Rule patterns are
  structural anchors (`<instructions>`, `<example>`, tag boundaries, line
  counts), and replacement text is original wording.
* The synthetic fixtures use invented content and example paths
  (`/home/example/...`); they are not a copy of recorded traffic.
* The recorder already redacts `Authorization` and `Proxy-Authorization`.
  Credentials are neither needed nor present in the repository, this document,
  the fixture or the tests.
* The corpus itself remains local. No ticket comment includes prompt text; only
  aggregates are reported.

## Verification plan

1. **Reproduce the aggregates.** Run
   `./scripts/analyse-prompt-preambles --data-dir data` and compare the manifest
   hashes and counts with the table above. The script is read-only.
2. **Validate the rule set and aggregate maths.** Run the full
   `./scripts/test.sh`. To run only the new files without the coverage floor,
   add `--no-cov`:
   `./scripts/test.sh tests/test_prompt_rules_example.py tests/test_analyse_prompt_preambles.py --no-cov`.
   The tests load the analysis script, so they exercise its rule engine,
   validator and corpus reader: schema, unique ids, system-only roles (including
   text that would match in a user message), a match for every rule on the
   chat and agent synthetic fixtures, per-rule and full-set idempotence on both
   shapes, per-class match-rate reporting, preservation of the tool-linked
   blocks, a bounded saving, live-file exclusion, a clean empty-corpus report
   and that no prompt text reaches stdout. The aggregate tests pin the
   percentile, shared-prefix, taxonomy, sample-floor, turn-semantics and saving
   calculations behind the published figures.
3. **Load it through #153.** `PROMPT_TRIM_ENABLED=true` with the example file;
   confirm validation succeeds. An invalid or unreadable file must log `ERROR`
   once and disable trimming while requests are still served.
4. **Dry-run first.** `PROMPT_TRIM_DRY_RUN=true`, then inspect the
   `prompt_trim` record entries and the `prompt_trim_rules_total{rule,action,mode}`
   counters for the expected 100% match rates. Recorded `request_body` remains
   the forwarded (post-trim) body; `chars_before` is the evidence of removal.
5. **Re-validate on drift
   ([#154](https://github.com/ggeorgovassilis/llm-gauze/issues/154)).** Follow
   [Re-validation](#re-validation):
   capture a fresh corpus into a new, empty directory with the
   [#152](https://github.com/ggeorgovassilis/llm-gauze/issues/152) protocol,
   analyse that directory only, and compare the per-rule match rate and measured
   saving with the baseline. File a follow-up ticket to update or retire a stale
   rule; do not edit it silently.
6. **Quality check before enabling.** #153 should compare a small representative
   sample with trimming off/on (and with the identity rule alone) on the local
   model. The corpus proves the size and recurrence, not the answer quality.

## Re-validation

The rules match text produced by another product. A VS Code/Copilot update can
change the preamble wording and every rule silently stops matching, so context
is consumed as before and nothing alerts. This is the standing procedure for
[#154](https://github.com/ggeorgovassilis/llm-gauze/issues/154): it reuses the
[#152](https://github.com/ggeorgovassilis/llm-gauze/issues/152) corpus protocol
and the committed analysis command. It adds no code; the
script already emits every metric the thresholds compare.

### Baseline

Measured in [#171](https://github.com/ggeorgovassilis/llm-gauze/issues/171) on
the current dated corpus (11,152 unique requests: 6,730 `user`, 4,408 `agent`,
14 `other`) with `config/prompt_rules.example.json`. The dated records were
captured with prompt trimming off or in dry-run, so each record's forwarded
`request_body` still carries the client's pre-trim preamble. A re-validation
corpus must be captured under the same condition (step 1) or it is not
comparable.

Per rule, per request class:

| Rule id | user match rate | user median saved / match | agent match rate | agent median saved / match |
| --- | ---: | ---: | ---: | ---: |
| `replace-identity-policy` | 100% (6,730 / 6,730) | 98 chars | 100% (4,408 / 4,408) | 138 chars |
| `compact-output-formatting-tail` | 45.4% (3,053 / 6,730) | 115 chars | 0% (0 / 4,408) | — |
| `discard-output-formatting-example` | 45.5% (3,064 / 6,730) | 195 chars | 3.7% (165 / 4,408) | 668 chars |
| `compact-file-folder-symbol-links` | 0% (0 / 6,730) | — | 13.4% (589 / 4,408) | 999 chars |
| `compact-github-reference-formatting` | 0% (0 / 6,730) | — | 13.4% (589 / 4,408) | 499 chars |

Per-class aggregate baselines:

| Class | Median content saved / request | Median share of request body | Median share of message content |
| --- | ---: | ---: | ---: |
| `user` | 98 chars | 3.78% | 2.81% |
| `agent` | 138 chars | 0.99% | 1.77% |

The corpus-wide aggregate is **138 content characters per request** (p95 1,636),
**2.65%** of the request body and **2.35%** of message content. Full tables are
in [Starter rule set](#starter-rule-set) and [Measured saving](#measured-saving).

### Regression thresholds

A result is a regression when a row falls below its threshold. Compare per
request class; a corpus-wide rate hides a class that stopped matching.

| Rule id | Class | Baseline match rate | Regression when below | Baseline median saved / match | Regression when below |
| --- | --- | ---: | ---: | ---: | ---: |
| `replace-identity-policy` | user | 100% | 50% | 98 chars | 49 chars |
| `replace-identity-policy` | agent | 100% | 50% | 138 chars | 69 chars |
| `compact-output-formatting-tail` | user | 45.4% | 22.7% | 115 chars | 57.5 chars |
| `discard-output-formatting-example` | user | 45.5% | 22.75% | 195 chars | 97.5 chars |
| `discard-output-formatting-example` | agent | 3.7% | 1.85% | 668 chars | 334 chars |
| `compact-file-folder-symbol-links` | agent | 13.4% | 6.7% | 999 chars | 499.5 chars |
| `compact-github-reference-formatting` | agent | 13.4% | 6.7% | 499 chars | 249.5 chars |

| Class | Median content saved / request | Regression when below | Median share of request body | Regression when below | Median share of message content | Regression when below |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `user` | 98 chars | 49 chars | 3.78% | 1.89% | 2.81% | 1.405% |
| `agent` | 138 chars | 69 chars | 0.99% | 0.495% | 1.77% | 0.885% |

The thresholds are proportional (half the baseline): compare rates and medians,
not raw match counts, because a re-validation corpus can be smaller. Any single
row crossing its threshold is a regression for that rule in that class. The
common case is a rule that stops matching entirely: its match rate falls to 0%
and the class aggregate saving loses that rule's contribution.

A run is only comparable when `saving.idempotent` is `true` and
`rule_validation.errors` is empty. If either check fails, file a bug ticket
instead of treating the result as drift.

### Procedure

1. **Capture a fresh corpus with the
   [#152](https://github.com/ggeorgovassilis/llm-gauze/issues/152) protocol
   into an isolated directory.**
   Point `DATA_DIR` at a new, empty directory for this run (in the container
   `/data/revalidation-2026-10`, which maps to the host's
   `data/revalidation-2026-10`; keep `RECORD_FILE=records.jsonl`) and run the
   gateway with `RECORDING_ENABLED=true`. Keep prompt trimming off for the
   capture: leave `PROMPT_TRIM_ENABLED=false` (the default). Alternatively set
   `PROMPT_TRIM_ENABLED=true` with `PROMPT_TRIM_DRY_RUN=true`, which records
   the would-be changes but forwards the original body. Dry-run alone records
   nothing: with `PROMPT_TRIM_ENABLED=false` the transform is disabled and only
   increments `prompt_trim_skipped_total{reason="disabled"}`, so an operator
   looking for `prompt_trim` entries will not see any. Do not capture with
   `PROMPT_TRIM_ENABLED=true` and
   `PROMPT_TRIM_DRY_RUN=false`: every record then holds an already-trimmed
   body, the analysis applies the rules to their own output, and the idempotent
   rules match nothing, so nearly every rule reports 0% — a false regression
   that is not drift. Do not reuse `data/`: it
   still holds the baseline `records-*.jsonl` files, and the script reads
   every matching file in the supplied directory, so fresh traffic would be
   aggregated with the baseline and a rule that stopped matching could never
   cross the thresholds. Confirm the directory contains no `records-*.jsonl`
   before starting. Use VS Code/Copilot normally against the gateway. Rotation
   happens only when the recorder starts, so restart the gateway exactly once
   after the last capture to rotate the final live `records.jsonl` into a dated
   `records-<stamp>.jsonl`; the live file itself is excluded and only the dated
   files are read. Do not restart again: the live `records.jsonl` is created on
   the first write (`source/app/recorder.py`), not at startup, so a second
   restart rotates a zero-turn dated file only if a non-empty live file exists.
   A rotated file without a user turn fails the `sample_floor` check, because
   every dated file must contain a user turn. If a zero-turn dated file was
   produced, remove it from the re-validation directory before step 2. Keep
   them local; `data/` is gitignored. The sample floor is at least 100 forwarded
   requests over at least three dated files, each containing a user turn.
2. **Confirm the sample before comparing.** Run the command with `--data-dir
   <isolated dir>` and check that `corpus.sample_floor.met` is `true`. Confirm
   `corpus.files` lists only this run's dated snapshots (no baseline file
   names) and that `corpus.totals.requests` matches the number of requests
   captured — use the `requests_total` increase over the capture window, or the
   gateway log, as the source for that count. `corpus.data_dir` echoes the
   directory that was read. Note the file hashes so the run is reproducible. A
   corpus below the floor, or one that includes baseline files, is not
   comparable.
3. **Confirm the capture was untrimmed, per class.** Before trusting any match
   rate, check both request shapes. For a chat/Ask record
   (`x-initiator: user`), verify that its system `request_body` still carries
   the `<example>` block that `discard-output-formatting-example` targets. For
   an agent record (`x-initiator: agent`), verify that its system
   `request_body` still carries `<file_folder_and_symbol_links>`, which
   `compact-file-folder-symbol-links` targets. The committed set applies five
   rules; a block's presence shows only that the rule targeting it did not
   remove it, not that earlier rules had not run. Counting marker occurrences
   keeps prompt text off the terminal and out of the report:

   ```bash
   jq -r '.request_body | fromjson? | .messages[]? | select(.role == "system") | .content' \
     data/revalidation-2026-10/records-*.jsonl | grep -c '<example>'
   jq -r '.request_body | fromjson? | .messages[]? | select(.role == "system") | .content' \
     data/revalidation-2026-10/records-*.jsonl | grep -c '<file_folder_and_symbol_links>'
   ```

   A count near zero can mean either that the corpus was captured with trimming
   applied or that the client no longer emits the block. First confirm step 1's
   capture settings. If the capture ran with `PROMPT_TRIM_ENABLED=false` or
   `PROMPT_TRIM_DRY_RUN=true` and a count is still near zero, treat the
   missing block as drift and continue to step 4; discard and recapture only
   when step 1's settings were not met. Do not infer the capture condition from
   `prompt_trim` entries — they record rule applications, not whether the
   forwarded body was trimmed, and dry-run also writes them. These checks only
   see the example and file-link blocks; treat the per-class match rates in
   step 5 as the authoritative signal for every rule.
4. **Run the committed analysis command** against the isolated directory (the
   same script and committed example rules as the
   [#171](https://github.com/ggeorgovassilis/llm-gauze/issues/171) baseline):

   ```bash
   ./scripts/analyse-prompt-preambles --data-dir data/revalidation-2026-10
   ```

   Replace the directory with the one from step 1. It is read-only, reads only
   the dated `records-*.jsonl` files in that directory (never the live
   `records.jsonl`), prints aggregates only and never emits prompt text. Use
   `--rules` only to check a different deployed rule file, and say so in the
   result, because the baselines above are for the committed example set.
5. **Compare per-rule results per class.** For each entry in `rules`, read
   `by_class.user` and `by_class.agent` (`match_rate` and
   `median_chars_saved_per_matched_request`) and check them against the
   per-class threshold table. Check `matched_requests` too when the class size
   changed. The corpus-wide `match_rate` is still reported, but the per-class
   values are the thresholds.
6. **Compare the per-class aggregate saving.** In `request_classes`, read
   `user.saving` and `agent.saving`: `content_chars_saved.median`,
   `share_of_request_body.median` and `share_of_message_content.median`. The
   p95 values are informative but are not thresholds.
7. **Act on a crossed threshold.** File a new follow-up ticket to update or
   retire the stale rule. Include the rule id, baseline versus observed match
   rate and saving, the command, the gateway commit and the corpus manifest
   (file hashes and counts); include no prompt text. Do not edit the rule or
   this baseline silently: the follow-up ticket owns the fix and the refreshed
   baseline. Retire a rule outright when the client no longer emits the block.
8. **Record a clean run.** If no threshold is crossed, note the date, gateway
   commit, corpus manifest and outcome (for example as a comment on the
   re-validation ticket). No rule or baseline change is needed.

If the committed script cannot answer a comparison this procedure needs, that is
a separate tooling ticket; do not add ad-hoc code as part of a re-validation.

### When to run

- After any VS Code/Copilot update that changes prompt composition: release
  notes about the system prompt, instructions, tools, agents or modes, or the
  first recorded requests showing new, renamed or reworded preamble blocks.
- Otherwise periodically: at least once a quarter, and whenever the runtime
  signals below show that a rule has stopped matching.

The runtime signals are an early warning, not a substitute: they show a drop on
live traffic, while this procedure measures it against the corpus baseline.

### Runtime signals

The runtime already exposes these signals; none needs new code.

- `prompt_trim_skipped_total{reason}` counts skipped-trim events. `reason` is
  `disabled` (trimming off by configuration) or `invalid_rules` (the rule file
  failed to load or validate), incremented once per affected request; or
  `scan_bound`, incremented once per message skipped because it exceeded the
  per-message scan limit, so a partial run contributes skipped messages rather
  than requests. Check it first: a nonzero `disabled` or `invalid_rules` rate
  means trimming is off, while `scan_bound` means it was only partly applied,
  so flat rule counters do not indicate drift.
- `prompt_trim_rules_total{rule,action,mode}` increments once per rule
  application; `mode` is `apply` or `dry_run`. If a rule stops matching, its
  series stays flat while requests continue. The counter has no request
  denominator, so divide its increase over an interval by the increase in
  `requests_total` over the same interval to estimate the observed match rate.
  Treat that ratio as an estimate: `requests_total` also counts
  non-chat-completion routes. Use the corpus match rate for the threshold
  comparison.
- Each recorded exchange carries `prompt_trim`: a list with one entry per
  application, or `null` when no rule applied (including when trimming is
  disabled). Each entry has `rule`, `action`, `index`, `role`, `chars_before`
  and `chars_after`. A rule id disappearing from records that used to carry it
  is the same drop; `chars_before - chars_after` is that application's saving.
  Dry-run records the entries without changing the forwarded body, which makes
  it the safest way to watch for drift.

Stale rules are retired or updated through a new ticket, never edited silently.

## Limitations

* The corpus is one developer's VS Code/Copilot sessions on a local model over
  five dates. It clears the sample-size floor but is not a controlled
  experiment, and the task mix is specific to those sessions.
* There is no trim/no-trim quality measurement. The decisions rely on purpose,
  structural coupling and conservative defaults, not on model output quality.
* Match rates are corpus facts, not guarantees. The rules are anchored to
  another product's structure and will drift; #154 is the mitigation.
* The analysis measures characters, not tokens or cache bytes. Character
  savings are comparable across requests but not a token budget.
* The live `data/records.jsonl` continues to grow and was excluded. Snapshotting
  it would add a sixth file and a different manifest; this analysis intentionally
  uses only the dated files.
