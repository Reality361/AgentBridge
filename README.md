# AgentBridge

AgentBridge 把本地 Git 状态和项目备注压缩成一份人可读的 `HANDOFF.md`，供 Codex、Claude Code 或其他 Agent 接手。运行需要 Python 3.11+ 和 Git，核心功能离线可用，没有第三方运行依赖。

```mermaid
flowchart LR
    git["Local Git state"] --> snapshot["Capture snapshot"]
    notes["Project notes"] --> handoff["Generate handoff"]
    snapshot --> handoff
    handoff --> document["HANDOFF.md"]
    document --> verify["Verify against current Git state"]
    git -.-> verify
    verify --> resume["Resume in Codex, Claude Code, or another agent"]
    classDef input fill:#f4f2ed,stroke:#a5aca3,color:#20332a
    classDef step fill:#e6f0ea,stroke:#568371,color:#20332a
    classDef artifact fill:#215848,stroke:#215848,color:#fff
    class git,notes input
    class snapshot,handoff,verify,resume step
    class document artifact
```

## Agent Skill

[`context-handoff`](.agents/skills/context-handoff/SKILL.md) 把生成、校验和接手流程提供给支持 Agent Skills 的工具。Skill 调用 AgentBridge CLI，请先准备 Python 3.11+ 和 Git，并按下文安装 CLI，或保留一份 AgentBridge 源码。

- **Codex** 在 AgentBridge 仓库中打开新会话即可发现 Skill。用于其他项目时，将整个 `context-handoff` 目录复制到目标项目的 `.agents/skills/`。可输入 `$context-handoff 为当前项目生成一份交给 Claude Code 的交接文档`。
- **Claude Code** 将同一个 `context-handoff` 目录复制到目标项目的 `.claude/skills/`，然后输入 `/context-handoff`，或直接描述要生成、校验或接手的交接任务。

## 运行

在源码目录可以直接用 `python -m agentbridge`。带 `--repo` 可处理其他仓库，也可以指向其子目录。Windows PowerShell 5.1 示例：

```powershell
Set-Location -LiteralPath 'D:\GitHub\AgentBridge'
python -m agentbridge --repo 'D:\GitHub\待交接 项目 [示例]' snapshot
```

如果希望直接使用 `agentbridge` 命令，在本项目目录运行 `python -m pip install .`。首次打包安装可能需要下载构建依赖。安装后可从待交接的仓库直接运行 agentbridge。

## 交接流程

1. 把 [上下文示例](examples/context.toml) 复制到待交接仓库的 `.agentbridge/context.toml`，按需填写，或用 `--context 路径.toml` 指定仓库内的其他文件。各字段为 UTF-8 字符串，字段可省略。Git 状态直接采集，任务、决策、测试等由项目备注提供，缺失项显示「未知」。
2. 预览快照和目标提示词，确认内容后写入。目标可选 `codex`、`claude` 或 `generic`。生成文件需要支持硬链接的文件系统，例如 NTFS。
3. 交接后运行 `verify`，接手时运行 `resume` 并把提示词交给新 Agent。旧交接可用 `undo --apply` 移入独立归档目录，终端会给出归档位置。需要恢复时，确认根目录没有同名文件，再把归档内的文件移回。

```powershell
agentbridge snapshot
agentbridge handoff --target codex
agentbridge handoff --target codex --apply
agentbridge verify
agentbridge resume
agentbridge undo
agentbridge undo --apply
```

快照列出最多 100 条变更路径，记录暂存区及工作区增删行数。验证比较分支、HEAD、完整路径状态和受跟踪文件的两份 Diff 摘要，排除根目录 `HANDOFF.md` 和 `.agentbridge/`。未跟踪文件只检查名称与状态，其内容改动可能不会被发现。测试结果由备注提供，可附原始证据位置，工具不会运行测试。命令退出码 `0` 表示成功，`1` 表示 Git 状态已变化，`2` 表示参数或运行错误。

命令通过本地 Git 读取状态，生成的文件包含变更路径及明确提供的备注。建议在使用 AgentBridge 的仓库把 `/HANDOFF.md` 和 `/.agentbridge/` 加入本地 Git 排除规则，向其他 Agent 分享前审阅交接内容。

## 开发验证

```powershell
python -m unittest discover -s tests -v
```

自动化测试在临时 Git 仓库运行，覆盖快照、交接、验证和撤销，以及尚无提交的仓库和包含中文及特殊字符的路径。可选的实证研究见 [交接对照实验](experiment.md)。
