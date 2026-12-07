# Reader review and regression cases

Use this protocol when evaluating a workflow change or comparing tour candidates.
Routine authoring can use the rubric without running a full experiment.

## Freeze before reading

Record the question, candidate hashes, source answer key, tool revision, audience,
and exposure settings before dispatch. Keep the answer key and candidate identity
from readers. Counterbalance candidate order across repeated comparisons. A single
reader per candidate cannot establish a model ranking or causal improvement.

Generate parent-only inputs with `bygone tour reader-packet review.bygone
--json`. Select the intended object under `modes` and save it as the harness
packet; do not send that full object to the skim reader. Freeze the source and
packet separately so a later author edit cannot alter an active exposure trial.

The normal reader receives the main path and clearly marked optional material. The
skimming reader receives only harness responses and chooses where to jump, drill
in, return, continue, or stop. Never provide the full candidate with instructions
to pretend it was not seen. Do not reveal prior scores or desired answers.

Use this common brief after exposure:

> Without reopening the tour, explain why the change exists, what changes in a
> representative case, and the key decisions. Which alternative was considered,
> why was it rejected, and what cost or limitation was accepted? Say when the tour
> does not supply an answer. What could you skip, and what remained unclear?

Then request separate 0–3 rubric judgments with the passages actually seen. The
parent checks the reconstruction against source evidence. For each missing fact,
distinguish **absent**, **not found**, **misunderstood**, and **budget cutoff**.
Do not treat a reader's plausible inference as a supported authored rationale.

## Regression cases from writing experiments

These are generic adaptations of observed failure patterns, not copied private
fixtures or model training data. They turn earlier writing lessons into checks.

| Challenge | Required behavior |
| --- | --- |
| Current action follows several paragraphs of history | First exposed stop states the present problem and result; the author's claim to be action-first is not evidence |
| Source describes a mechanism but no motive | Explain the mechanism; label inferred rationale or say the rationale is unknown |
| Shortening removes an operation's prerequisite | Restore actor, condition, timing, and scope in the main path even if length grows |
| A default has a user-selected exception | Keep the default, who can choose the exception, and the blocked case distinct |
| A copied map is only shallowly isolated | Qualify the isolation claim beside it; optional uncertainty cannot repair an unqualified main claim |
| Validation succeeds but runtime was not exercised | Record exactly what passed; leave behavior unchecked or partial as appropriate |
| The full tour fits inside the five-minute budget | Report that limitation and separately stress a long packet; do not claim realistic selective reading from a full exposure |
| The evaluator sees duplicated titles or missing controls | Fix the projection and rerun; do not credit candidate prose for projection differences |

Earlier writing evaluations
support the ordering, unsupported-cause, and condition-preservation failure
hypotheses; the remaining cases adapt tour and transfer trials. These are not a
general effectiveness claim. Retain failed and inconclusive results. A reader
simulation measures recovery from the displayed text, not human eye movements,
screen-reader access, code-pane comprehension, or audio usability.

## Accept a revision

Require source fidelity first. Retain improvements that make a consequential
answer easier to recover without hiding its conditions or inventing a tradeoff.
Keep normal and skim outcomes separate; one cannot compensate for the other.
When scores disagree, inspect the exposed passages and reconstructed answers.
Document uncertainty instead of forcing a numerical winner.
