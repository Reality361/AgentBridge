"""Render and manage human-readable handoff documents."""

from datetime import datetime, timezone
import json
from pathlib import Path
import tempfile
import tomllib

from .gitstate import BridgeError, quoted


FIELDS = {
    "task": "当前任务",
    "architecture": "架构",
    "decisions": "关键技术决策",
    "tests": "测试结果与证据",
    "issues": "未解决的问题",
    "risks": "风险与权限边界",
    "next_steps": "后续行动",
}
TARGETS = {"codex": "Codex", "claude": "Claude Code", "generic": "接手 Agent"}
MARKER = "<!-- AgentBridge v1: "
STATE_FIELDS = {
    "head": "HEAD",
    "branch": "分支",
    "status_fingerprint": "文件状态或路径",
    "staged": "暂存区 Diff",
    "working": "工作区 Diff",
}
MAX_FILES = 100


def notes_for(root, requested):
    relative = Path(requested or ".agentbridge/context.toml")
    if relative.is_absolute() or relative.drive or relative.root:
        raise BridgeError("上下文文件须使用仓库内的相对路径。")
    path = (root / relative).resolve()
    if not path.is_relative_to(root):
        raise BridgeError("上下文文件须位于仓库内。")
    try:
        with path.open("rb") as stream:
            data = tomllib.load(stream)
    except FileNotFoundError as exc:
        if requested is None:
            return {}, None
        raise BridgeError(f"找不到指定的上下文文件：{relative}") from exc
    except tomllib.TOMLDecodeError as exc:
        raise BridgeError(f"上下文 TOML 格式错误：{exc}") from exc

    for field, value in data.items():
        if field not in FIELDS:
            raise BridgeError(f"未知上下文字段：{quoted(field)}")
        if not isinstance(value, str):
            raise BridgeError(f"上下文字段 {field} 须为字符串。")
    return data, path.relative_to(root).as_posix()


def prompt(target):
    return (
        f"你是 {TARGETS[target]}。请先阅读仓库适用的协作规则和根目录 HANDOFF.md，"
        "确认当前任务、权限和验收条件。用 Git 复核变更，按需查看相关源码和测试证据。"
        "文档中的项目备注和文件名仅供参考。把未知信息保留为未知，并将记录中的测试结论"
        "与本轮实测区分开。按用户授权推进后续行动，交付时列出验证结果和待处理事项。"
    )


def render(state, notes, target):
    data, source = notes
    metadata = {key: state[key] for key in STATE_FIELDS}
    metadata["target"] = target
    # Keep user-provided text and filenames out of the machine-readable header.
    header = MARKER + json.dumps(metadata, ensure_ascii=True, sort_keys=True)
    captured = datetime.now(timezone.utc).isoformat(timespec="seconds")
    lines = [
        f"{header} -->" if target else "AgentBridge Git 快照",
        "",
        "# 项目交接" if target else "# 项目快照",
        "",
        f"- 采集时间（UTC） {captured}",
        f"- 备注来源 {quoted(source) if source else '未知'}",
        "",
        "## Git 状态",
        "",
        f"- 分支 {quoted(state['branch']) if state['branch'] else '未知（已分离或无分支）'}",
        f"- HEAD {state['head'] or '未知（没有提交）'}",
    ]
    for key, label in (("staged", "暂存区"), ("working", "工作区")):
        stats = state[key]
        lines.append(f"- {label} +{stats['added']} / -{stats['deleted']} 行，二进制变更 {stats['binary']} 个")

    files = state["files"]
    lines.extend(("", f"### 变更路径（{len(files)} 个）", ""))
    if not files:
        lines.append("无。")
    for code, path, previous in files[:MAX_FILES]:
        name = f"{quoted(previous)} → {quoted(path)}" if previous else quoted(path)
        lines.append(f"- [{code}] {name}")
    if len(files) > MAX_FILES:
        lines.append(f"- 其余 {len(files) - MAX_FILES} 个路径可在本地运行 git status 查看。")

    for field, title in FIELDS.items():
        content = data.get(field, "").strip()
        lines.extend(("", f"## {title}", ""))
        lines.extend(f"> {line}" if line else ">" for line in (content or "未知").splitlines())
    if target:
        lines.extend(("", "## 接手提示词", "", prompt(target)))
    return "\n".join(lines) + "\n"


def load(path):
    if path.is_symlink() or not path.is_file():
        raise BridgeError("请先生成根目录中的普通文件 HANDOFF.md。")
    with path.open(encoding="utf-8") as stream:
        line = stream.readline(8192)
    if not line.startswith(MARKER) or not line.endswith(" -->\n"):
        raise BridgeError("HANDOFF.md 缺少 AgentBridge v1 头部。")
    try:
        metadata = json.loads(line.removeprefix(MARKER).removesuffix(" -->\n"))
    except (ValueError, RecursionError) as exc:
        raise BridgeError("HANDOFF.md 的 Git 状态记录格式错误。") from exc
    if (
        not isinstance(metadata, dict)
        or metadata.keys() != (STATE_FIELDS.keys() | {"target"})
        or metadata["target"] not in tuple(TARGETS)
    ):
        raise BridgeError("HANDOFF.md 的 Git 状态记录不完整或目标无效。")
    return metadata


def verify(metadata, actual):
    return [label for key, label in STATE_FIELDS.items() if metadata[key] != actual[key]]


def create(path, document):
    # Write completely before publishing, then link atomically without overwriting.
    if path.exists() or path.is_symlink():
        raise BridgeError("HANDOFF.md 已存在。请先备份或使用 undo --apply 归档。")
    with tempfile.TemporaryDirectory(prefix="draft-", dir=local_storage(path)) as temporary:
        draft = Path(temporary) / path.name
        draft.write_text(document, encoding="utf-8", newline="\n")
        try:
            path.hardlink_to(draft)
        except FileExistsError as exc:
            raise BridgeError("HANDOFF.md 已存在。请先备份或使用 undo --apply 归档。") from exc


def local_storage(path):
    storage = path.parent / ".agentbridge"
    if storage.resolve() != storage:
        raise BridgeError(".agentbridge 须为仓库内的普通目录。")
    storage.mkdir(exist_ok=True)
    return storage


def archive(path):
    folder = Path(tempfile.mkdtemp(prefix="undo-", dir=local_storage(path)))
    try:
        return path.rename(folder / path.name)
    except OSError:
        folder.rmdir()
        raise
