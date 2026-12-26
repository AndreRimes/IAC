# Notion updates

Update the task page directly with the Notion MCP: set the Status property and post
the content as a comment on the page. The poller has already set the task to
In progress.

| Checkpoint | Status | Content |
| --- | --- | --- |
| Awaiting planning decisions | Paused | Pending questions, recommendations and a link to the T3 thread |
| SPEC.md and PLAN.md ready or revised | Plano em revisão | SPEC.md without its Status section, then the full PLAN.md |
| Plan approved | In progress | Branch name |
| Cube preview ready | Paused | Private preview URL, steps to test, and a link to the T3 thread |
| Preview feedback received | In progress | Changes being applied |
| PR opened | Em review | PR link, the council score table and, for Cube, the SonarQube result |
| PR adjustments started | In progress | The findings being applied |
| PR adjustments pushed | Em review | What changed, the new council round and, for Cube, the SonarQube result |
| Blocked or stopped | Paused | The reason and what the user must decide |

Take the thread link from T3 metadata. If T3 exposes none, give the thread title and
branch.

If the Notion MCP is not connected or a write fails, tell the user once and continue;
never block the pipeline on Notion.
