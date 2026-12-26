---
name: council
description: Trigger this if the user says 'council', or when another skill runs a council review.
---

# Council

A calling skill, such as software-pipeline, can override any rule below.

Bring in three delegates to help with the user's request, usually for review or
feedback. Use one strong model from each of three different providers, at high reasoning
effort. If the user's instructions name council members, use those. Otherwise pick the
latest flagship model from each provider, for example Claude Opus, GPT Sol, and Gemini
Pro. If you cannot reach three providers, or a named member is unavailable, report it
instead of substituting.

In T3 Code, use `orchestrator_capabilities` to resolve the models, then `delegate_task`
to start one delegate per model in parallel. Elsewhere, use the harness's subagent tools.

A delegate cannot see your chat. Give each one a self-contained brief: the request, the
worktree path and branch, and the path of every file it must read in full, or the text
of any file it cannot read. Keep reviews read-only: start delegates with read-only access
when the harness offers it, and tell them not to edit files, commit or push.

## Code review

1. Address outstanding PR comments, fix known issues and run the relevant checks first.
   Skip fixes to code the user wants to replace.
2. Give each delegate [review.md](review.md) as the review method and output format.
3. Summarize the useful findings, disagreements and recommended next steps.
4. Fix the findings you agree with and request a fresh review. Each full pass is one
   round. Repeat until all delegates are satisfied.

Fight to keep the scope limited: list findings outside it as follow-ups.

Put the results in the PR description, before the model and harness line at the end
(C = correctness, R = readability). If the PR is open, edit the description instead of
posting a comment. If there is no PR, put them in the final reply.

```markdown
## Council review

Rounds: 2

| Delegate | Round 1 | Round 2 |
| --- | --- | --- |
| Claude Opus | C 7 / R 6 | C 9 / R 9 |
| GPT Sol | C 8 / R 7 | C 10 / R 9 |
| Gemini Pro | C 7 / R 7 | C 9 / R 8 |
```

If a delegate gives no score, write `no score`. Do not invent one.
