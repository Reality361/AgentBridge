# Project notes

AgentBridge reads `.agentbridge/context.toml` by default. A custom TOML file can be selected with `--context` using its path relative to the target repository root. Preserve existing notes, including any fields you cannot verify or that belong to someone else's work.

When a written handoff needs facts from the active session, read the existing notes and merge verified additions into a UTF-8 TOML file within the target repository. If the default file already exists and you only need the new context for this handoff, put the merged notes in a separate file under `.agentbridge/` and pass its relative `--context` path. Use the same file for the preview and the final write. For a read-only preview, use the existing notes and report any additional session context separately.

All supported fields are optional top-level strings.

| Field | What to record |
| --- | --- |
| `task` | Goal and acceptance criteria |
| `architecture` | Relevant entry points and components |
| `decisions` | Confirmed decisions, reasons, and source paths |
| `tests` | Commands and observed outcomes, with evidence paths when available. Mark planned checks as pending. |
| `issues` | Known blockers and unresolved questions |
| `risks` | Known risks and the limits of the task's authorization |
| `next_steps` | First concrete action for the receiving agent |

Leave missing facts omitted. Record short evidence references instead of copying full logs or conversation history.
