"""AI가 쓴 글이 규칙에 맞는지 검사하고 다듬는 파일."""

import re
from dataclasses import dataclass, field

COMMIT_TITLE_RECOMMENDED = 50
COMMIT_TITLE_MAX = 72
PR_TITLE_MAX = 80

PR_SECTIONS = ["Why", "What", "How to Test"]
PLACEHOLDER = "- (직접 작성해 주세요)"

TITLE_PATTERN = re.compile(r"(feat|fix|docs|style|test|refactor|chore)(\([^)]+\))?!?: ?\S")
SECTION_PATTERN = re.compile(
    r"[#*\s]*(why|what|how to test)\s*(\([^)]*\))?[\s:*]*", re.IGNORECASE
)
BULLET_PATTERN = re.compile(r"^(\s*)[*•-]\s+")


@dataclass
class Draft:
    """다듬은 제목과 본문, 사람이 확인할 점을 담는 상자."""

    title: str
    body: str
    notes: list[str] = field(default_factory=list)


def is_fence(line):
    """코드 블록 표시(```)로 시작하는 줄인지 확인한다."""
    return line.strip().startswith("```")


def split_title(text, notes):
    """AI가 쓴 글을 제목 한 줄과 나머지 줄로 나눈다."""
    lines = text.strip().splitlines()
    # 제목을 꾸미는 기호(#, *, `, 따옴표)는 떼고 비교한다.
    cleaned = [line.strip().strip("#*`\"' ") for line in lines]

    found = [i for i, line in enumerate(cleaned) if TITLE_PATTERN.match(line)]
    if found:
        index = found[0]
        if any(cleaned[:index]) and not is_fence(lines[0]):
            notes.append("제목 앞에 있던 글을 지웠습니다.")
    else:
        index = next((i for i, line in enumerate(cleaned) if line), None)
        if index is None:
            notes.append("AI가 제목을 쓰지 않았습니다. 직접 작성해 주세요.")
            return "chore: (직접 작성해 주세요)", []
        notes.append("제목에 feat, fix 같은 종류가 없습니다. 확인해 주세요.")

    rest = lines[index + 1 :]
    # 여는 표시 없이 닫는 표시만 남았으면 지운다.
    if rest and is_fence(rest[-1]) and sum(map(is_fence, rest)) % 2 == 1:
        rest.pop()
    return cleaned[index].rstrip("."), rest


def limit_title(title, max_length, notes):
    """제목이 너무 길면 단어 사이에서 자른다."""
    if len(title) <= max_length:
        return title
    notes.append(f"제목이 {len(title)}자라서 {max_length}자 이내로 잘랐습니다.")
    cut = title[: max_length - 1]
    if " " in cut[max_length // 2 :]:
        cut = cut.rsplit(" ", 1)[0]
    return cut.rstrip() + "…"


def tidy_bullets(lines, notes, name):
    """불릿 기호를 "- "로 맞추고, 불릿이 없으면 넣는다."""
    lines = "\n".join(lines).strip().splitlines()
    lines = [BULLET_PATTERN.sub(r"\1- ", line.rstrip()) for line in lines]
    if any(line.lstrip().startswith("- ") for line in lines):
        return lines

    if not lines or is_fence(lines[0]):
        notes.append(f"{name}에 설명이 없습니다. 직접 작성해 주세요.")
        return [PLACEHOLDER, *lines]
    notes.append(f"{name}에 불릿을 넣었습니다.")
    return ["- " + lines[0].lstrip(), *lines[1:]]


def check_commit(text):
    """커밋 메시지를 검사하고 다듬는다."""
    notes = []
    title, lines = split_title(text, notes)
    title = limit_title(title, COMMIT_TITLE_MAX, notes)
    if len(title) > COMMIT_TITLE_RECOMMENDED:
        notes.append(
            f"제목이 {len(title)}자입니다. "
            f"{COMMIT_TITLE_RECOMMENDED}자 이내를 권장합니다."
        )
    if any(line.strip() for line in lines):  # 본문은 없어도 된다.
        lines = tidy_bullets(lines, notes, "본문")
    return Draft(title, "\n".join(lines).strip(), notes)


def check_pr(text):
    """PR 제목과 본문을 검사하고 다듬는다."""
    notes = []
    title, lines = split_title(text, notes)
    title = limit_title(title, PR_TITLE_MAX, notes)

    sections = {name: [] for name in PR_SECTIONS}
    names = {name.lower(): name for name in PR_SECTIONS}
    found = set()
    current = "What"  # 첫 제목보다 앞에 나온 글은 What에 넣는다.
    for line in lines:
        match = SECTION_PATTERN.fullmatch(line)
        if match:
            current = names[match.group(1).lower()]
            found.add(current)
        else:
            sections[current].append(line)

    body = []
    for name in PR_SECTIONS:
        if name not in found:
            notes.append(f"빠진 {name} 제목을 넣었습니다.")
        body += [f"## {name}", *tidy_bullets(sections[name], notes, name), ""]
    return Draft(title, "\n".join(body).strip(), notes)