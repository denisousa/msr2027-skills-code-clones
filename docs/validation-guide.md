# Manual Validation Guide

Guide for the two reviewers labeling skill candidates (RQ1) and duplication-related commits
(RQ2): the **human** reviewer (an author) and the **agent** reviewer (an AI coding agent,
Claude). Both follow the same labels and rules below.
File formats: [`specs/001-duplication-skills-genealogy/contracts/validation-files.md`](../specs/001-duplication-skills-genealogy/contracts/validation-files.md).

## Workflow

1. The pipeline creates `data/interim/validation/skills/human.csv` and `agent.csv` (same items,
   blank decisions). The human and the agent label **independently**: the agent never reads
   `human.csv` while labeling, and the human does not open `agent.csv` before finishing.
2. For each row, open the file in `content_path` (the full `SKILL.md` text, saved locally) or the
   `link` (GitHub), read the whole skill, and fill `decision` and `comment`. Do not edit
   `item_id`, `link`, `content_path`, `matched_terms`, or `matched_text`.
   - Human: `comment` is optional.
   - Agent: `comment` is a one-line rationale for every item, so each label can be audited. The
     agent's model id is set in `validation.agent_model` (config) and recorded in the results.
3. Run `uv run python scripts/4_consolidate_skill_validation.py`. When both sheets are complete
   it writes the final decisions, `disagreements.csv` (both labels and comments), and the
   agreement (kappa). On disagreement the **human's label is final** (`origin = human_decision`);
   there is no third reviewer.

`matched_terms` lists the heuristic terms that matched and `matched_text` the exact words each
one matched (e.g. `DRY; Remove duplicates`). They help you find the relevant passage (search for
the text in the file), but **decide from the whole skill** in `content_path`.

## Skill labels

The question: *does the skill explicitly address code duplication — detecting, avoiding,
removing, or refactoring duplicated source code?*

### `primary`

Code duplication is the skill's **main purpose**.

- A skill that runs a clone detector (e.g., jscpd, PMD CPD) and asks the agent to refactor the
  reported clones.
- A "deduplicate code" or "DRY refactoring" skill whose steps are about finding repeated logic
  and extracting shared functions or modules.

### `secondary`

The skill has **an explicit instruction about code duplication**, but its main purpose is
something else.

- A general coding-guidelines skill with an item "Follow DRY: extract repeated logic into
  helpers instead of copy-pasting."
- A code-review skill whose checklist includes "flag duplicated code."
- A refactoring skill covering many smells, one of which is duplicated code.

### `not_relevant`

No explicit instruction about **code** duplication.

- "Remove duplicate rows before loading" — duplication of **data**, not code.
- "Run a dry run before deploying" or "DRY_RUN=1" — `DRY` means simulation, not the principle.
- "Avoid duplicate API requests", "deduplicate notifications/events/emails" — runtime behavior.
- "Don't repeat the question to the user" — conversational repetition.
- A passing mention with no instruction (e.g., a changelog line "removed duplicated code").

### Borderline cases

- **Code reuse is a way of avoiding code duplication.** An explicit instruction to reuse
  existing code (functions, components, modules, utilities, shared helpers) instead of writing
  new or similar code counts as an instruction about code duplication, even when the words
  "duplicate" or "repeat" do not appear → `secondary` (or `primary` if reuse to avoid
  duplication is the skill's main purpose). Merely recommending a library or framework, with no
  instruction to reuse code instead of rewriting it, stays `not_relevant`.
- DRY mentioned only as a name in a list of principles (e.g., "SOLID, DRY, KISS") with no
  instruction → `secondary` if the skill tells the agent to follow those principles, otherwise
  `not_relevant`.
- When unsure between two labels, choose the lower one and explain in `comment`.

## Commit labels (RQ2)

`duplication_related`: the message states that the commit removes, reduces, or refactors
duplicated/copy-pasted **code** (e.g., "extract common helper to avoid duplication",
"remove copy-pasted validation", "DRY up handlers").

`not_duplication_related`: anything else, including data or runtime duplicates ("fix
duplicate key error", "dedup rows", "prevent duplicate requests") and closing duplicate issues
or pull requests.
