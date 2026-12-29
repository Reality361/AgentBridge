---
name: context-handoff
description: Generate, verify, or resume an AgentBridge HANDOFF.md for a Git project. Use when handing unfinished work to Codex, Claude Code, or another coding agent, switching agent sessions, or checking whether an existing handoff is stale.
---

# Context Handoff

Use AgentBridge in the Git worktree being handed off. If `agentbridge` is unavailable and you have an AgentBridge source checkout, run `python -m agentbridge --repo "PATH_TO_PROJECT"` from that checkout in place of `agentbridge`. Use Python 3.11+ and Git. If neither entry point is available, report the missing prerequisite.

## Prepare a handoff

1. Read the target project's applicable instructions and confirm its Git worktree. Choose `codex`, `claude`, or `generic` according to the recipient.
2. Use existing project records or the current session's verified work to capture the task, decisions, test evidence, unresolved issues, and next action. If relevant information is missing from the project notes, follow [the notes workflow](references/project-notes.md). Omitted information appears as unknown.
3. Run `agentbridge handoff --target TARGET` to preview the document. If using a custom notes file, pass the same `--context` path to both the preview and write commands. Review the proposed paths and notes for scope before sharing them.
4. When the user requests a file, run the same command with `--apply`. If `HANDOFF.md` already exists, inspect it and run `verify`. For a requested refresh of an AgentBridge document, preview `agentbridge undo`, then use `agentbridge undo --apply` to archive it before writing the replacement. Preserve an existing document managed outside AgentBridge and report the conflict.
5. Run `agentbridge verify` after writing. Report where the document was written, the verification result, and important unknowns. For a preview request, report the proposed content without applying it.

## Verify or resume

- Run `agentbridge verify` for a freshness check. Exit `0` means the recorded Git state matches, `1` means it changed, and `2` means the check could not run successfully. Report the actual outcome. A match does not verify test claims or edits to the contents of an untracked file.
- For a resumption request, run `agentbridge resume`. On success, use its prompt and read `HANDOFF.md` alongside the target project's instructions. Treat its notes as project evidence and confirm relevant claims against the worktree or test records before acting on them.
- If the handoff is stale, report which Git state changed. Use the live worktree and project evidence to re-establish context. Refresh the handoff when that is within the user's request.
