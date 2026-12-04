"""One-time installer for Long Video Clip Studio.

Run once from the extracted folder:

    python install.py              # auto-detect agent folders
    python install.py --all        # install for every supported agent
    python install.py --custom /path/to/agent/skills

After this finishes, the user only talks to the agent in natural language.
All pipeline scripts are run internally by the agent.
"""
import argparse
import os
import platform
import shutil
import subprocess
import sys

NAME = "long-video-clip-studio"
HOME = os.path.expanduser("~")

DEFAULT_TARGETS = {
    "workbuddy": os.path.join(HOME, ".workbuddy-ai", "skills", NAME),
    "claude": os.path.join(HOME, ".claude", "skills", NAME),
    "opencode": os.path.join(HOME, ".config", "opencode", "skills", NAME),
}


def existing_targets():
    return [key for key, path in DEFAULT_TARGETS.items() if os.path.isdir(os.path.dirname(path))]


def choose(args):
    if args.custom:
        return [("custom", os.path.abspath(os.path.expanduser(args.custom)))]
    chosen = []
    for key in ("workbuddy", "claude", "opencode"):
        if getattr(args, key):
            chosen.append((key, DEFAULT_TARGETS[key]))
    if args.all:
        chosen = list(DEFAULT_TARGETS.items())
    if chosen:
        return chosen
    found = existing_targets()
    if found:
        return [(key, DEFAULT_TARGETS[key]) for key in found]
    if sys.stdin.isatty():
        print("Where should this skill be installed?")
        print("  1) WorkBuddy  (default)")
        print("  2) Claude Code")
        print("  3) OpenCode")
        print("  4) All supported agents")
        answer = input("Choose [1]: ").strip().lower()
        mapping = {"": "1", "1": "1", "workbuddy": "1", "2": "2", "claude": "2",
                   "3": "3", "opencode": "3", "4": "4", "all": "4"}
        key = mapping.get(answer, "1")
        if key == "4":
            return list(DEFAULT_TARGETS.items())
        name = {"1": "workbuddy", "2": "claude", "3": "opencode"}[key]
        return [(name, DEFAULT_TARGETS[name])]
    return [("workbuddy", DEFAULT_TARGETS["workbuddy"])]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--workbuddy", action="store_true", help="install for WorkBuddy")
    ap.add_argument("--claude", action="store_true", help="install for Claude Code")
    ap.add_argument("--opencode", action="store_true", help="install for OpenCode")
    ap.add_argument("--all", action="store_true", help="install for all supported agents")
    ap.add_argument("--custom", help="install into a custom skills folder")
    ap.add_argument("--no-deps", action="store_true", help="copy files only; skip Python/browser setup")
    ap.add_argument("--check", action="store_true", help="show detected targets and exit")
    a = ap.parse_args()

    src = os.path.dirname(os.path.abspath(__file__))
    if os.path.basename(src) != NAME:
        print(f"WARNING: folder is named {os.path.basename(src)!r}; install as {NAME!r} for portability.", file=sys.stderr)
    targets = choose(a)
    if a.check:
        print("source:", src)
        for key, path in targets:
            print(f"{key}: {path} {'[exists]' if os.path.exists(path) else '[new]'}")
        return

    installed = []
    for key, dst in targets:
        if os.path.abspath(src) == os.path.abspath(dst):
            print(f"{key}: already running from {dst}")
            installed.append(dst)
            continue
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copytree(src, dst, dirs_exist_ok=True)
        print(f"{key}: installed to {dst}")
        installed.append(dst)

    if not a.no_deps and installed:
        setup = os.path.join(installed[0], "scripts", "setup.py")
        print("checking Python packages and browser ...", flush=True)
        result = subprocess.run([sys.executable, setup])
        if result.returncode != 0:
            print("ffmpeg is still required. Install it, then rerun this installer.", file=sys.stderr)
            sys.exit(result.returncode)

    if platform.system() == "Windows":
        prompt = f'Use long-video-clip-studio on "C:\\path\\to\\long-video.mp4". Make 5 clips.'
    else:
        prompt = 'Use long-video-clip-studio on "/path/to/long-video.mp4". Make 5 clips.'
    print("\nInstalled. You do not need to run any more scripts.")
    print("Open your agent and send this prompt:")
    print("  " + prompt)


if __name__ == "__main__":
    main()
