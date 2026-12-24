"""Git에서 변경된 파일 목록과 변경 내용을 모으는 파일."""

import subprocess
from dataclasses import dataclass
from pathlib import Path


class GitError(Exception):
    """Git 정보를 모으지 못했을 때 쓰는 오류."""


@dataclass
class GitChanges:
    """모은 결과를 한데 담는 상자."""

    branch: str
    files: list[str]
    diff: str


def run_git(args, ok_codes=(0,)):
    """Git 명령어를 실행하고 출력된 글자를 돌려준다."""
    command = ["git", "-c", "core.quotepath=false", *args]
    try:
        result = subprocess.run(
            command,
            capture_output=True,
            encoding="utf-8",
            errors="replace",
        )
    except FileNotFoundError as error:
        raise GitError("Git이 설치되어 있지 않습니다.") from error

    if result.returncode not in ok_codes:
        raise GitError(f"Git 명령 실행 실패: {result.stderr.strip()}")
    return result.stdout


def parse_status(text):
    """git status 결과를 브랜치 이름, 파일 목록, 새 파일 목록으로 나눈다."""
    branch = ""
    files = []
    new_files = []
    items = iter(text.split("\0"))

    for item in items:
        if not item:
            continue
        if item.startswith("## "):
            branch = item[3:].split("...")[0]
            continue

        code, path = item[:2], item[3:]
        files.append(path)
        if code == "??":
            new_files.append(path)
        if "R" in code or "C" in code:
            next(items, None)  # 이름이 바뀐 파일은 옛 이름이 뒤따라오므로 건너뛴다.

    return branch, files, new_files


def collect_changes():
    """현재 폴더의 Git 변경 사항을 모두 모은다."""
    if not Path(".git").exists():
        raise GitError("Git 프로젝트의 맨 위 폴더에서 실행해 주세요.")

    status = run_git(
        ["status", "--porcelain", "--branch", "--untracked-files=all", "-z"]
    )
    branch, files, new_files = parse_status(status)

    no_commits = "No commits yet on "
    if branch.startswith(no_commits):
        branch = branch.removeprefix(no_commits)
        diffs = [run_git(["diff", "--cached"]), run_git(["diff"])]
    else:
        diffs = [run_git(["diff", "HEAD"])]

    # git diff는 새 파일을 보여 주지 않으므로, 빈 파일과 비교해서 내용을 얻는다.
    # --no-index는 차이가 있으면 1을 돌려주므로 1도 정상으로 본다.
    for path in new_files:
        diffs.append(
            run_git(["diff", "--no-index", "--", "/dev/null", path], ok_codes=(0, 1))
        )

    return GitChanges(branch=branch, files=files, diff="".join(diffs))


if __name__ == "__main__":
    try:
        changes = collect_changes()
    except GitError as error:
        raise SystemExit(f"[ERROR] {error}")

    if not changes.files:
        print("[INFO] 변경 사항이 없습니다.")
    else:
        print(f"[INFO] 현재 브랜치: {changes.branch}")
        print(f"[INFO] Git status 수집 완료: {len(changes.files)}개 파일 변경 감지")
        for name in changes.files:
            print(f"  - {name}")
        print(f"[INFO] Git diff 수집 완료: {len(changes.diff.splitlines())}줄")