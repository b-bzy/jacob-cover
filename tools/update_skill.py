#!/usr/bin/env python3
"""Refresh installed Jacob skills from b-bzy's main branches."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import subprocess

SKILLS = ("jacob-start", "jacob-cut", "jacob-head", "jacob-layout",
          "jacob-cover", "jacob-excalidraw", "jacob-convert", "jacob-publish")


def git(repo, *args, check=True, timeout=45):
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env.update(GIT_TERMINAL_PROMPT="0", GIT_CONFIG_NOSYSTEM="1",
               GIT_CONFIG_GLOBAL=os.devnull,
               GIT_SSH_COMMAND="ssh -o BatchMode=yes -o ConnectTimeout=8")
    return subprocess.run(
        ["git", "-c", "core.hooksPath=/dev/null", "-c", "core.fsmonitor=false",
         "-c", "submodule.recurse=false", "-C", str(repo), *args],
        env=env, capture_output=True, text=True, check=check, timeout=timeout,
    )


def refresh(repo, skill, check_only=False):
    allowed = {f"https://github.com/b-bzy/{skill}{suffix}" for suffix in ("", ".git")}
    allowed |= {f"git@github.com:b-bzy/{skill}.git", f"ssh://git@github.com/b-bzy/{skill}.git"}
    if not (repo / ".git").exists():
        return "需要 Git 克隆版"
    try:
        remote = git(repo, "remote", "get-url", "origin").stdout.strip()
        if remote not in allowed:
            return "origin 与已知技能仓库不匹配"
        if git(repo, "branch", "--show-current").stdout.strip() != "main":
            return "当前在其他分支"
        local = git(repo, "rev-parse", "HEAD").stdout.strip()
        git(repo, "fetch", "--no-tags", "--no-recurse-submodules", "origin", "refs/heads/main")
        upstream = git(repo, "rev-parse", "FETCH_HEAD^{commit}").stdout.strip()
        dirty = git(repo, "status", "--porcelain", "--untracked-files=normal").stdout
        if local == upstream and dirty:
            return f"提交一致 {local[:10]}，本机有工作改动"
        if local == upstream:
            return f"已是最新 {local[:10]}"
        ancestor = git(repo, "merge-base", "--is-ancestor", local, upstream, check=False)
        if ancestor.returncode != 0:
            return f"本地版本领先或已分叉 {local[:10]}，上游 {upstream[:10]}"
        if dirty:
            return f"上游有更新 {upstream[:10]}，本机有工作改动"
        if check_only:
            return f"可更新 {local[:10]} → {upstream[:10]}"
        if (git(repo, "rev-parse", "HEAD").stdout.strip() != local
                or git(repo, "branch", "--show-current").stdout.strip() != "main"
                or git(repo, "status", "--porcelain").stdout):
            return "检测期间本机版本已变化"
        git(repo, "merge", "--ff-only", "--no-edit", upstream, timeout=90)
        return f"已更新 {git(repo, 'rev-parse', 'HEAD').stdout.strip()[:10]}"
    except (OSError, subprocess.SubprocessError):
        return "GitHub 暂时不可达，或无读取权限，沿用本机版本"


def main():
    here = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, help="检查工作区中的八个 Jacob Skill")
    parser.add_argument("--check", action="store_true", help="仅检查版本")
    args = parser.parse_args()
    if args.workspace:
        jobs = [(args.workspace.resolve() / name, name) for name in SKILLS]
    else:
        name = here.name
        if name not in SKILLS:
            parser.error("请显式指定含 Jacob 仓库的工作区目录")
        jobs = [(here, name)]
    with ThreadPoolExecutor(max_workers=min(4, len(jobs))) as pool:
        results = list(pool.map(lambda job: refresh(*job, check_only=args.check), jobs))
    for (_, name), result in zip(jobs, results):
        print(name, result)
    if any(not result.startswith(("已是最新", "已更新", "可更新")) for result in results):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
