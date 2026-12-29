# AgentBridge

**用 `context-handoff` Skill 把未完成的工作交给下一个 Agent。**

当你要换会话、换模型，或在 Codex 和 Claude Code 之间继续同一个任务时，让 AgentBridge 生成一份 `HANDOFF.md`。交接包含本地 Git 状态、当前目标、关键决策、已知测试结果和下一步。接手的 Agent 可以先校验仓库状态，再从具体事项继续。

## 用 `context-handoff` Skill 开始

在 AgentBridge 仓库中新开 Codex 会话，输入这条消息：

```text
$context-handoff 为当前项目生成一份交给 Claude Code 的交接文档，记录已验证的结果和下一步。
```

| 工具 | 如何在其他项目中启用 | 如何调用 |
| --- | --- | --- |
| Codex | 将整个 `context-handoff` 目录复制到目标仓库的 `.agents/skills/` | `$context-handoff` 加上交接要求 |
| Claude Code | 将同一个目录复制到目标仓库的 `.claude/skills/` | `/context-handoff` 加上交接要求 |

Skill 的入口是 [`SKILL.md`](.agents/skills/context-handoff/SKILL.md)。它使用本地 CLI，需要 Python 3.11+ 和 Git。可以[安装 CLI](#安装-agentbridge)，也可以在调用时提供 AgentBridge 源码的位置。

### 从交接到接手

- **交接时**，请 Agent 预览或生成 `HANDOFF.md`。它会采集 Git 状态，并根据可核实的项目记录整理上下文。缺失信息标为「未知」。
- **接手时**，请新 Agent 使用 `context-handoff` 校验交接并继续。若 Git 状态有变化，先确认差异，再决定是否需要更新交接文档。

```mermaid
flowchart LR
    sender["交接 Agent"] --> skill["context-handoff Skill"]
    git["本地 Git 状态"] --> cli["AgentBridge CLI"]
    notes["项目备注"] --> cli
    skill --> cli
    cli --> document["HANDOFF.md"]
    document --> verify["校验当前 Git 状态"]
    verify --> receiver["接手 Agent"]
    classDef focus fill:#215848,stroke:#215848,color:#fff
    classDef step fill:#e6f0ea,stroke:#568371,color:#20332a
    class skill,document focus
    class sender,git,notes,cli,verify,receiver step
```

## 安装 AgentBridge

从 AgentBridge 源码目录安装。首次构建可能需要下载构建依赖。CLI 安装后可在待交接仓库中离线使用，没有第三方运行依赖。

```powershell
python -m pip install .
```

也可以从 AgentBridge 源码目录直接运行。`--repo` 可指定目标仓库或其子目录：

```powershell
python -m agentbridge --repo 'D:\GitHub\待交接 项目 [示例]' snapshot
```

## 直接使用 CLI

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
