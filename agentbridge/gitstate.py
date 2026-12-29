"""Read the local Git state without updating the index or exposing patches."""

import hashlib
import json
import os
from pathlib import Path
import subprocess


class BridgeError(Exception):
    """An error the CLI can report without a traceback."""


PATHS = ("--", ".", ":(top,exclude,literal)HANDOFF.md", ":(top,exclude,literal).agentbridge")
REPOSITORY_ENV = ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE")


def git(directory, *args, allowed=(0,)):
    env = os.environ.copy()
    for name in REPOSITORY_ENV:
        env.pop(name, None)
    env["GIT_OPTIONAL_LOCKS"] = "0"
    env["LC_ALL"] = "C"
    try:
        result = subprocess.run(
            ["git", "-C", os.fspath(directory), *args],
            env=env,
            capture_output=True,
            timeout=60,
            check=False,
        )
    except FileNotFoundError as exc:
        raise BridgeError("找不到 Git。请安装 Git 并将其加入 PATH。") from exc
    except subprocess.TimeoutExpired as exc:
        raise BridgeError(f"Git {args[-1] if len(args) == 1 else args[0]} 超时。") from exc
    if result.returncode not in allowed:
        message = result.stderr.decode("utf-8", errors="replace").strip()
        raise BridgeError(message or f"Git 退出码 {result.returncode}。")
    return result


def root_for(directory):
    directory = Path(directory).resolve()
    if not directory.is_dir():
        raise BridgeError(f"目录不存在：{directory}")
    root = git(directory, "rev-parse", "--show-toplevel").stdout.rstrip(b"\r\n")
    return Path(os.fsdecode(root) if os.name != "nt" else root.decode("utf-8"))


def digest(data):
    return hashlib.sha256(data).hexdigest()


def head_for(root):
    head = git(root, "rev-parse", "--verify", "--quiet", "HEAD", allowed=(0, 1))
    commit = head.stdout.decode("ascii").strip() or None
    branch = git(root, "symbolic-ref", "--quiet", "--short", "HEAD", allowed=(0, 1))
    return commit, branch.stdout.decode("utf-8", errors="replace").strip() or None


def status_for(root):
    return git(root, "status", "--porcelain=v1", "-z", "--untracked-files=all",
               "--ignore-submodules=none", *PATHS).stdout


def changed_files(status):
    fields = iter(status.split(b"\0"))
    changes = []
    for entry in fields:
        if not entry:
            continue
        code = entry[:2].decode("ascii")
        path = entry[3:].decode("utf-8", errors="backslashreplace")
        previous = None
        if "R" in code or "C" in code:
            previous = next(fields).decode("utf-8", errors="backslashreplace")
        changes.append((code, path, previous))
    return changes


def diff_for(root, *mode):
    options = ("--no-ext-diff", "--no-textconv", "--no-color", "--no-renames",
               "--no-relative", "--ignore-submodules=none")
    stats = git(root, "diff", *mode, *options, "--numstat", "-z", *PATHS).stdout
    added = deleted = binary = 0
    for entry in stats.split(b"\0"):
        if not entry:
            continue
        plus, minus, _path = entry.split(b"\t", 2)
        if plus == b"-":
            binary += 1
        else:
            added += int(plus)
            deleted += int(minus)

    patch = git(root, "diff", *mode, *options, "--binary", *PATHS).stdout
    return {"added": added, "deleted": deleted, "binary": binary,
            "fingerprint": digest(patch)}


def collect(root):
    for _attempt in range(2):
        commit, branch = head_for(root)
        status = status_for(root)
        staged = diff_for(root, "--cached")
        working = diff_for(root)
        if head_for(root) == (commit, branch) and status_for(root) == status:
            return {
                "head": commit,
                "branch": branch,
                "status_fingerprint": digest(status),
                "staged": staged,
                "working": working,
                "files": changed_files(status),
            }
    raise BridgeError("采集期间 Git 状态发生变化。请稍后重试。")


def quoted(value):
    return json.dumps(value, ensure_ascii=False)
