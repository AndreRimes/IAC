---
name: council
description: Trigger this if the user says 'council', or when another skill runs a council review.
---

# Council

A calling skill, such as software-pipeline, can override any rule below.

Before an audit, address outstanding PR comments, fix known issues, and run
relevant checks. Give council the updated implementation; do not defer known
fixes until reviews return. If the user wants to discard the implementation
and explore new ideas, skip fixes to code being replaced.

Bring in three delegates to help with the user's request, usually for review
or feedback. Use one strong model from each of three different providers, at
high reasoning effort. If the user's instructions name council members, use
those. Otherwise pick the latest flagship model from each provider, for
example Claude Opus, GPT Sol, and Gemini Pro.

In T3 Code, use `orchestrator_capabilities` to resolve the models, then
`delegate_task` to start one delegate per model in parallel. Elsewhere, use
the harness's subagent tools. If you cannot reach three providers, or a named
member is unavailable, report it instead of substituting.

A delegate cannot see your chat. Give each one a self-contained brief: the
request, the worktree path and branch, and the full text of every file it needs.

For review or feedback, keep their work read-only: start them with read-only
access when the harness offers it, and tell them in the brief that they must not
edit files, commit or push. For a code review, give each delegate the full
code-review-and-quality skill as the review method and ask it to answer in
that skill's output format, labeling every finding Critical, Required or Nit.
Collect their responses and
summarize the useful findings, disagreements, and recommended next steps.

For a code review, ask each delegate for a score out of 10; with
code-review-and-quality, that is its C and R scores.
Count each full review pass as one round.
A fresh review after fixes starts a new round.

If the work ends in a pull request, put the results in the PR description.
Put this section before the model and harness line at the end:

```markdown
## Council review

Rounds: 2

| Delegate | Round 1 | Round 2 |
| --- | --- | --- |
| Claude Opus | 7/10 | 9/10 |
| GPT Sol | 8/10 | 10/10 |
| Gemini Pro | 7/10 | 9/10 |
```

If a delegate gives no score, write `no score`. Do not invent one.
If the PR is open, edit the description. Do not post a comment for this.
If there is no PR, put the same results in the final reply only.

If you agree with their recommendations, make the changes and request a fresh
review after. Continue this process until all delegates are satisfied with the
outcome.

Do not let repeated reviews result in scope creep. It is your job to fight to
keep scope limited.
