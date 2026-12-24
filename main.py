"""Git 변경 내용으로 커밋 메시지와 PR 초안을 만드는 프로그램."""

import argparse
import io
import sys
from pathlib import Path

from gitgen.ai_client import (
    DEFAULT_MAX_TOKENS,
    DEFAULT_MODEL,
    DEFAULT_TEMPERATURE,
    AIError,
    ask_ai,
    get_api_key,
)
from gitgen.git_collector import GitError, collect_branch_changes, collect_changes
from gitgen.prompts import build_prompt, build_rules
from gitgen.safety import MAX_FILES, MAX_LINES, make_safe, mask_secrets
from gitgen.validator import check_commit, check_pr


def positive_int(text):
    """1 이상의 정수만 받는다."""
    number = int(text)
    if number < 1:
        raise argparse.ArgumentTypeError("1 이상의 숫자를 적어 주세요.")
    return number


def temperature_value(text):
    """0부터 2까지의 숫자만 받는다."""
    number = float(text)
    if not 0 <= number <= 2:
        raise argparse.ArgumentTypeError("0부터 2까지의 숫자를 적어 주세요.")
    return number


def read_convention(text):
    """팀 컨벤션 파일의 내용을 읽는다."""
    try:
        return Path(text).read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as error:
        raise argparse.ArgumentTypeError(
            f"컨벤션 파일을 읽지 못했습니다: {text}"
        ) from error


def read_options(argv=None):
    """터미널에 적은 명령어와 옵션을 읽는다."""
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--model", default=DEFAULT_MODEL, help="사용할 AI 모델")
    common.add_argument(
        "--temperature",
        type=temperature_value,
        default=DEFAULT_TEMPERATURE,
        help="답의 다양함 (0~2)",
    )
    common.add_argument(
        "--max-tokens",
        type=positive_int,
        default=DEFAULT_MAX_TOKENS,
        help="답의 최대 길이",
    )
    common.add_argument("--reason", default="", help="AI에게 알려 줄 변경 이유")
    common.add_argument(
        "--convention",
        type=read_convention,
        metavar="FILE",
        help="팀의 작성 규칙을 적은 파일",
    )
    common.add_argument(
        "--safe-mode",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="비밀 정보를 가리고 보내는 양을 제한 (기본: 켜짐)",
    )
    common.add_argument(
        "--max-files",
        type=positive_int,
        default=MAX_FILES,
        help="안전 모드에서 보낼 최대 파일 수",
    )
    common.add_argument(
        "--max-lines",
        type=positive_int,
        default=MAX_LINES,
        help="안전 모드에서 보낼 최대 줄 수",
    )
    common.add_argument(
        "--dry-run",
        action="store_true",
        help="AI를 부르지 않고, 보낼 내용만 미리 보기",
    )

    parser = argparse.ArgumentParser(
        description="Git 변경 내용으로 커밋 메시지와 PR 초안을 만듭니다."
    )
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("commit", parents=[common], help="커밋 메시지 만들기")
    pr = commands.add_parser("pr", parents=[common], help="PR 제목과 본문 만들기")
    pr.add_argument("--base", default="main", help="비교할 기준 브랜치")
    return parser.parse_args(argv)


def prepare_prompt(changes, options):
    """변경 내용을 안전하게 바꿔 AI에게 보낼 글을 만든다."""
    if not options.safe_mode:
        print("[WARN] 안전 모드가 꺼져 있어 변경 내용을 그대로 보냅니다.")
        return build_prompt(
            changes.branch, changes.files, changes.diff, options.reason
        )

    safe = make_safe(changes.diff, options.max_files, options.max_lines)
    files, files_masked = mask_secrets("\n".join(changes.files))
    reason, reason_masked = mask_secrets(options.reason)
    masked_count = safe.masked_count + files_masked + reason_masked
    print(
        f"[INFO] 안전 모드: 비밀 정보 {masked_count}곳 가림, "
        f"파일 {safe.sent_files}/{safe.total_files}개, "
        f"{safe.sent_lines}/{safe.total_lines}줄 전송"
    )
    return build_prompt(
        changes.branch,
        files.splitlines(),
        safe.text,
        reason,
        shortened=safe.sent_lines < safe.total_lines,
    )


def print_summary(changes):
    """어떤 파일이 바뀌었는지 보여 준다."""
    print("\n--- 변경 요약 ---")
    print(f"범위: {changes.scope}")
    for name in changes.files[:10]:
        print(f"- {name}")
    if len(changes.files) > 10:
        print(f"- 그 밖의 파일 {len(changes.files) - 10}개")


def print_draft(command, draft):
    """완성된 초안을 구역을 나눠 보여 준다."""
    if command == "commit":
        print("\n--- Commit Message ---")
        print(draft.title)
        if draft.body:
            print(f"\n{draft.body}")
    else:
        print("\n--- PR Title ---")
        print(draft.title)
        print("\n--- PR Body ---")
        print(draft.body)
    print("----------------------")

    if draft.notes:
        print("\n--- 확인할 점 ---")
        for note in draft.notes:
            print(f"- {note}")
    print("\n[INFO] AI가 쓴 초안입니다. 내용을 확인한 뒤 사용해 주세요.")


def run(options):
    """모으기, 가리기, 부탁하기, 검사하기, 보여 주기를 순서대로 한다."""
    if options.command == "commit":
        changes = collect_changes()
    else:
        changes = collect_branch_changes(options.base)

    if not changes.files:
        print("[INFO] 변경 사항이 없습니다. 초안을 만들지 않고 종료합니다.")
        return

    print(f"[INFO] 현재 브랜치: {changes.branch}")
    print(f"[INFO] Git status 수집 완료: {len(changes.files)}개 파일 변경 감지")
    print(f"[INFO] Git diff 수집 완료: {len(changes.diff.splitlines())}줄")

    prompt = prepare_prompt(changes, options)
    if options.dry_run:
        print(f"\n--- AI에게 보낼 내용 ---\n{prompt}\n----------------------")
        print("\n[INFO] 미리 보기입니다. AI API를 호출하지 않았습니다.")
        return

    get_api_key()  # 키가 없으면 여기서 바로 알려 준다.
    if options.convention:
        print("[INFO] 팀 컨벤션 적용")
    print(f"[INFO] AI API 요청 중... (모델: {options.model})")
    answer = ask_ai(
        prompt,
        system=build_rules(options.command, options.convention),
        model=options.model,
        temperature=options.temperature,
        max_tokens=options.max_tokens,
    )
    draft = check_commit(answer) if options.command == "commit" else check_pr(answer)
    print("[DONE] 초안 생성 완료 (AI API 호출 1회)")

    print_summary(changes)
    print_draft(options.command, draft)


def main(argv=None):
    """프로그램을 시작하고, 오류가 나면 이유를 알려 준다."""
    options = read_options(argv)
    try:
        run(options)
    except (GitError, AIError) as error:
        raise SystemExit(f"[ERROR] {error}") from error


if __name__ == "__main__":
    # 터미널이 표시하지 못하는 글자가 있어도 멈추지 않게 한다.
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(errors="replace")
    main()