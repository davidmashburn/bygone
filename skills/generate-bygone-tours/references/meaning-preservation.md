# Preserve meaning while reducing reading effort

Use this check when shortening or reorganizing a tour's explanation. The same
check can support an explicitly requested edit to a PR description, design
document, or runbook; it does not expand the tour task into editing those sources.

## Identify what the reader needs

Identify the intended reader and the question or decision the text supports.
Before rewriting, derive must-retain claims directly from the evidence, not the
current draft: behavior, prerequisites, exceptions, required preparation, reuse,
deliverables, and evidence limits where consequential. Keep this inventory
internal unless the user asks for it or an unresolved ambiguity needs review.

Preserve the meaning needed for that question, not every fact in the original
draft. Drop irrelevant facts and repeated narration; move useful secondary
detail to accessible sources. Never move a condition or limitation out of the
default path when it changes a claim the reader will encounter there. Close
every optional branch and check the remaining explanation: exact approval scope,
prerequisites, prohibited actions, and material exceptions still belong beside
the behavior they govern. An optional branch can explain why a rule exists or
show more proof; it cannot be the only place the reader learns the rule.

Distinguish a source's claims from established facts. Preserve qualifications;
do not promote a proposal to implemented behavior, a test definition to a passing
test, or a referenced code region to proof of the narrative's interpretation.
If a claim conflicts with evidence, flag or correct it with attribution rather
than faithfully repeating an error or silently choosing a new meaning.

## Reduce the work required to follow the explanation

- Introduce a prerequisite before the conclusion that depends on it.
- Use one term consistently for a concept and define unfamiliar terms locally.
- Place decisive evidence close to the claim it supports.
- Remove repetition without removing a condition needed by a reader entering
  at that scene or section.
- Move optional detail behind a link only when the remaining explanation still
  supports its intended decision. Keep critical caveats beside the claim.

Preserve user-required structure and scope. Prefer a slightly longer explanation
when compression would force readers to reconstruct missing relationships.

## Compare the revision with the source

With branches closed, map each must-retain source claim to explicit main-path
text. Preserve negation, quantities, actor, timing, required versus optional work,
and which rule an exception qualifies. “Approval needed” does not preserve the
operation, scope, or effect of prior approval. Restore missing meaning; an anchor
to the complete rule does not make incomplete narration complete. Report material
omissions or changed claims; word counts and anchor coverage do not prove understanding.

For example, shortening "Retry a timed-out write only when its idempotency key
is present; otherwise surface the timeout" to "Retry timed-out writes" loses
the condition and failure behavior. "Retry timed-out writes with an idempotency
key; otherwise report the timeout" retains both.

For a consequential or substantial rewrite, use a fresh reading to answer the
reader's original question and locate the supporting evidence. If an independent
reader or agent is used, report the observed answers and limitations; agent
agreement does not establish human comprehension. Routine wording changes need
only the source-to-revision check.
