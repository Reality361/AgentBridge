"""Command-line interface for AgentBridge."""

import argparse
import sys

from .gitstate import BridgeError, collect, root_for
from .handoff import archive, create, load, notes_for, prompt, render, verify


def build_parser():
    parser = argparse.ArgumentParser(
        prog="agentbridge", description="在本地采集 Git 状态并生成跨 Agent 的项目交接文档。"
    )
    parser.add_argument("--repo", default=".", help="仓库或其子目录，默认为当前目录")
    commands = parser.add_subparsers(dest="command", required=True)
    snapshot = commands.add_parser("snapshot", help="预览 Git 状态和已记录的项目上下文")
    handoff = commands.add_parser("handoff", help="预览或生成 HANDOFF.md")
    for command in (snapshot, handoff):
        command.add_argument("--context", help="指定 UTF-8 TOML 上下文文件，路径相对仓库根目录")
    handoff.add_argument("--target", choices=("codex", "claude", "generic"), default="generic")
    handoff.add_argument("--apply", action="store_true", help="生成新的 HANDOFF.md")
    commands.add_parser("verify", help="检查 HANDOFF.md 的 Git 状态是否仍然匹配")
    commands.add_parser("resume", help="校验交接文件并输出接手提示词")
    undo = commands.add_parser("undo", help="预览或归档已生成的 HANDOFF.md")
    undo.add_argument("--apply", action="store_true", help="将交接文件移入本地归档")
    return parser


def run(args):
    root = root_for(args.repo)
    path = root / "HANDOFF.md"
    if args.command in ("snapshot", "handoff"):
        target = getattr(args, "target", None)
        document = render(collect(root), notes_for(root, args.context), target)
        if getattr(args, "apply", False):
            create(path, document)
            print(f"已生成：{path}")
        else:
            if args.command == "handoff":
                message = "已有同名文件，写入会被拒绝。" if path.exists() or path.is_symlink() else "用 --apply 写入。"
                print(f"预览，尚未写入。{message}", file=sys.stderr)
            print(document, end="")
        return 0

    metadata = load(path)
    if args.command == "undo":
        if args.apply:
            print(f"已归档：{archive(path)}")
        else:
            print("预览：将把 HANDOFF.md 移入 .agentbridge 下的独立归档目录。用 --apply 执行。")
        return 0

    differences = verify(metadata, collect(root))
    if differences:
        print(f"交接已过期，发生变化：{'、'.join(differences)}。", file=sys.stderr)
        return 1
    if args.command == "verify":
        print("Git 状态与交接一致。测试结论以原始证据为准。")
    else:
        print(prompt(metadata["target"]))
    return 0


def main():
    for stream in (sys.stdout, sys.stderr):
        if stream is not None and not stream.isatty():
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    args = build_parser().parse_args()
    try:
        return run(args)
    except (BridgeError, OSError, UnicodeError) as exc:
        print(f"AgentBridge：{exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
