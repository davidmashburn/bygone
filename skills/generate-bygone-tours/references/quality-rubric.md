# Bygone tour quality rubric

Use this rubric after validation and before presenting or handing off a generated tour.

## Primary reader outcomes

Score these dimensions separately from **0** (fails), **1** (substantial repair),
**2** (works with minor friction), to **3** (strong). Cite passages and reader
answers; do not substitute the author's self-assessment or average away failure.

| Dimension | Evidence of success | Failure to look for |
| --- | --- | --- |
| Gets to the point | First meaningful stop establishes why and what | Preamble, history, or itinerary before the change |
| Explains key decisions | Reader can state the choice, supported rationale, relevant alternative and tradeoff | Syntax recap; invented motives; unexplained choice |
| Makes the result concrete | Reader can apply the change to a representative case | Abstract benefit with no observable difference |
| Keeps depth optional | Main argument works with branches closed; labels predict useful additional answers | Essential rule hidden in detail; branches repeat the parent |

**Fidelity is a gate.** Unsupported certainty, material factual errors, or essential
conditions available only in optional content disqualify a candidate regardless
of scores. Explicitly unknown rationale is acceptable. A consequential limitation
stays beside its claim; routine provenance and verification go into expandable
Checks & evidence: provenance, claims, behavior, coverage, uncertainty. Each item
states an honest status and exposes its support without narrating the checklist.

Use an independent normal reader and, for comparative experiments, a fresh
five-minute skimming reader. The latter must receive bounded packets, never the
full candidate plus an instruction to ignore it. Let the reader choose jumps,
branches, and an early finish. After exposure, ask them to reconstruct why, what,
key decisions and uncertainties without the answer key. Adjudicate against source
facts afterward: distinguish absent information, not found, misunderstood, and
budget cutoff. Keep the two readers' outcomes separate. See
[reader-harness.md](reader-harness.md) for the reproducible exposure protocol and
its limits; model readers do not establish human usability.
Use [reader-review.md](reader-review.md) for blinded briefs, source adjudication,
and regression cases adapted from earlier writing experiments.

## Narrative

- Open with the problem and resulting behavior in one or two sentences.
  Include project context only when it helps explain this change. Link sources;
  keep routine dates, ownership, and review history out of the narration.
- Organize around consequential reader questions, not files, commits, features,
  or the author's investigation. A scene need not have several steps.
- Count the full narrated path as a cost diagnostic, never a quality score.
  Cut repeated framing and proof recitals; preserve the causal explanation and
  consequential conditions. Neither brevity nor exhaustive coverage earns a pass.
- Order concepts by dependency, not by filename or alphabetical order.
- Use short behavior titles and branch questions. Use the body for the missing cause,
  consequence, condition, or evidence, usually in one or two short sentences.
  Avoid "in this step," "as we can see," and explaining what the tour will explain.
- Explain why focused code matters instead of paraphrasing syntax. Do not turn
  shorter narration into dense jargon or a list of unexplained symbols.
- Omit optional summaries, bullets, and takeaways that repeat the title or body.
  When a field is required, keep it minimal and give it a distinct purpose.
- Avoid intent, safety, performance, or runtime claims that the evidence does not support.
- State the behavior or reader consequence before the mechanism that explains it.
- Use current domain and UI terms consistently; identify compatibility terminology
  where it remains necessary, rather than teaching it as the current product model.
- Put prerequisites and scope qualifications beside the claims they limit.
- If narration becomes a list of exceptions, investigate the code and prose using
  the shared comprehension pass linked from the skill before expanding the tour.

## Preserve meaning when simplifying

When shortening or reorganizing narration, use
[meaning-preservation.md](meaning-preservation.md) to check that the revision
preserves the conditions, exceptions, evidence, and uncertainty needed for the
reviewer's decision. Do not add a separate audit artifact for routine edits.

## Evidence

- Link included ticket, PR, and review claims to sources actually read. Distinguish
  requester, assignee, PR author, and actual reviewer; scope dates and review
  outcomes to the relevant PR/revision. Disclose material gaps without guessing.
- Link every walkthrough step to exact base or head evidence.
- Prefer changed lines; use unchanged context only when it establishes a required boundary.
- Connect behavior to its tests, error handling, or other concrete proof.
- Disclose binary and omitted evidence in the handoff; include it in the path
  when it limits a claim or could change the reader's conclusion.
- Treat rename identity as evidence; do not describe a rename as unrelated delete/add files.
- Ensure important production changes appear in the authored narrative or explain why the appendix is sufficient.

## Anchors

- Pin immutable base and head OIDs.
- Highlight the smallest changed semantic block that proves the narration, not the full implementation unit that contains it.
- Prefer three to eight lines and treat twelve lines as a soft maximum. Exceed that only when the whole cohesive block is necessary evidence for one claim.
- Include unchanged context only when it establishes a required boundary or dependency.
- For tests, focus the decisive assertion plus only the fixture setup needed to understand it; do not default to the whole test.
- When relevant evidence is non-contiguous, choose the strongest region or split the narration instead of spanning unrelated code.
- Use a unique, meaningful snippet rather than a whole function merely for uniqueness.
- Avoid snippets consisting only of punctuation, imports, formatting, or generated text.
- Never use line numbers or generated hunk indexes as durable identity.
- Let ambiguous or missing anchors fail loudly.

## Connections

- Show only relationships that answer a real reviewer question.
- Give each connection a causal, contractual, data-flow, ordering, or proof relationship.
- Avoid connections that merely say two files changed together.
- Keep the connection label understandable without reading implementation details first.

## Scope and pacing

- Put generated files, lockfiles, and broad mechanical edits in the appendix by default.
- Do not imply the tour exhaustively reviews every changed file.
- Prefer fewer strong stops over a complete file recital. Similar implementations
  can share one explanation with supporting links; retain separate attention
  when their contracts or failure behavior differ materially.
- Keep essential failure conditions and evidence limits with their claims.
  Place routine provenance, exhaustive case lists, and secondary mechanics in
  linked review documents or supported optional detail.
- Verify the default reading path in the actual presenter. Optional detail must
  be skippable; assigning every stop a depth label does not shorten the journey.
- Label optional branches with the question they answer. Each adds explanation
  or evidence to its parent; the main argument still works with branches closed.
  When supported, verify entering a branch, returning to the same parent, and
  continuing the main path without traversing optional stops. Before clicking,
  verify the UI identifies the active path, next destination, and skipped detail;
  expanding an outline group must not silently join it to the reading path.
  Check exported
  readers too when an export is part of the handoff.
- Preserve access to the complete change set.

## Editorial cut

Inspect the validator's `readingCosts[mode].narration` for each delivered mode:
main and optional `stops`/`words` count the spoken journey, including framing.
Older step-only counts miss that overhead; if narration metrics are unavailable,
inspect and count the rendered narration. Use `bygone tour narration <source>`
to read the complete default path in order, including generated framing.
Check opening → scene → first step for the same claim said twice. Omit generic
framing such as “The rules, in order.” Remove optional branches that repeat the
parent instead of answering an additional question.
For each stop, ask: what would the reader misunderstand or decide differently
without it? Delete or move it to optional detail if there is no concrete answer.
Merge repeated explanations, not unrelated claims. Then cut sentences that add
no information beyond the title, visible code, or an earlier stop. Omit optional
fields that only repeat other prose; move full OIDs and routine audit bookkeeping
to supported non-narrated metadata or source links. Remeasure after the cut.
Do not compress unrelated decisions into one dense stop to lower the count.

Check the result against the evidence: can the reader explain what changed,
why the important mechanism matters, and what could fail or remains unverified?
With branches closed, map each consequential requirement derived from the source
to explicit main-path text; an evidence anchor alone does not count. Preserve
actor, timing, and the rule each exception qualifies. Restore missing meaning,
including operation/scope and prior-approval rules rather than “approval needed.”
Word and stop counts expose reading cost; they do not prove clarity or justify
discarding consequential evidence.

For example, a retry change need not have separate stops titled "Inspect the
timeout," "Check the key," "Retry the write," and "Review the timeout test."
One stop can say: **Retry only keyed writes.** "A timed-out write is retried only
with an idempotency key; otherwise the timeout is returned. The test asserts
that an unkeyed write is sent once." Focus the guard and link the decisive test.
Keep a separate stop if another failure mode changes that conclusion; do not
claim the test passed unless it was run.

## Final checks

- `bygone tour validate ... --json` succeeds.
- Deconstructed tours contain no unqualified "Stage N" or "Step N"
  references; comparison stages and navigable tour steps use distinct nouns.
- The opening explains the problem and resulting behavior; independently
  authored modes each supply enough context to stand on their own.
- Every default-path stop survives the editorial cut. Extra length answers
  concrete reader questions; short bodies alone do not satisfy this check.
- Step transitions land on the intended file and code.
- The final step supplies proof or a clear reviewer conclusion.
- Omitted evidence and privacy implications are reported in the handoff.
