"""AI에게 보내기 전에 비밀 정보를 가리고 보내는 양을 줄이는 파일."""

import re
from dataclasses import dataclass

MAX_FILES = 10
MAX_LINES = 200

SECRET_NAME = r"(?:api[_-]?key|[_-]key|secret|passwd|password|token(?!s))"

# (찾을 모양, 바꿀 글자) 순서로 적는다. 위에서부터 차례대로 적용한다.
MASK_RULES = [
    # 키 파일 내용: BEGIN부터 END까지. END가 없으면 그 파일의 끝까지 가린다.
    (
        r"(?s)-----BEGIN [A-Z ]*PRIVATE KEY-----.*?"
        r"(?:-----END [A-Z ]*PRIVATE KEY-----|(?=\ndiff --git )|\Z)",
        "[PRIVATE_KEY]",
    ),
    # 모양이 정해진 키: Google, OpenAI 등, GitHub, AWS
    (r"\bAIza[\w-]{30,}", "[API_KEY]"),
    (r"\bAQ\.[\w-]{20,}", "[API_KEY]"),
    (r"\bsk-[\w-]{20,}", "[API_KEY]"),
    (r"\b(?:gh[pousr]_|github_pat_)\w{20,}", "[API_KEY]"),
    (r"\bAKIA[A-Z0-9]{16}\b", "[API_KEY]"),
    # 주소에 들어 있는 비밀번호: https://아이디:비밀번호@주소
    (r"(://[^\s:/@]+:)[^\s/@]+(?=@)", r"\1[SECRET]"),
    # password = "값" 처럼 따옴표로 감싼 값
    (
        rf"(?i)({SECRET_NAME}[\w-]*[\"']?\s*[:=]\s*)([\"'])(?:(?!\2)[^\n])+\2",
        r"\1\2[SECRET]\2",
    ),
    # PASSWORD=값 처럼 따옴표가 없는 값. 환경변수를 읽는 코드(os.)는 그대로 둔다.
    (
        rf"(?im)^([+\- ]?[ \t]*(?:export[ \t]+)?[\w.-]*{SECRET_NAME}[\w-]*"
        r"[ \t]*[:=][ \t]*)(?!os\.)[^\s\"'\[]\S{3,}",
        r"\1[SECRET]",
    ),
    # 개인정보: 이메일, 주민등록번호, 휴대전화 번호
    (r"\b\w[\w.+-]*@[\w-]+(?:\.[\w-]+)+", "[EMAIL]"),
    (r"(?<!\d)\d{6}-[1-4]\d{6}(?!\d)", "[ID_NUMBER]"),
    (r"(?<!\d)01[016789]-?\d{3,4}-?\d{4}(?!\d)", "[PHONE]"),
]


@dataclass
class SafeDiff:
    """가리고 줄인 결과를 한데 담는 상자."""

    text: str
    masked_count: int
    total_files: int
    sent_files: int
    total_lines: int
    sent_lines: int


def mask_secrets(text):
    """비밀 정보를 가린 글자와 가린 횟수를 돌려준다."""
    count = 0
    for pattern, replacement in MASK_RULES:
        text, found = re.subn(pattern, replacement, text)
        count += found
    return text, count


def make_safe(diff, max_files=MAX_FILES, max_lines=MAX_LINES):
    """비밀 정보를 가린 뒤, 정한 파일 수와 줄 수까지만 남긴다."""
    # 먼저 가려야 한다. 먼저 자르면 키의 일부만 남아서 못 알아볼 수 있다.
    masked, count = mask_secrets(diff)

    parts = [part for part in re.split(r"(?m)^(?=diff --git )", masked) if part]
    lines = "".join(parts[:max_files]).splitlines(keepends=True)
    text = "".join(lines[:max_lines])

    return SafeDiff(
        text=text,
        masked_count=count,
        total_files=len(parts),
        sent_files=len(re.findall(r"(?m)^diff --git ", text)),
        total_lines=len(masked.splitlines()),
        sent_lines=len(text.splitlines()),
    )