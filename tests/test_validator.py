"""validator.py가 규칙에 어긋난 글을 찾아 다듬는지 검사하는 파일."""

import unittest

from gitgen.validator import PLACEHOLDER, check_commit, check_pr

GOOD_COMMIT = "feat: 인사말 추가\n\n- 인사말을 출력 (hello.py)"
GOOD_PR = (
    "feat: 인사말 추가\n\n"
    "## Why\n- 인사가 필요함\n\n"
    "## What\n- 인사말을 출력\n\n"
    "## How to Test\n- hello.py 실행"
)


class CheckCommitTest(unittest.TestCase):
    def test_good_commit_is_kept(self):
        """규칙에 맞는 글은 바꾸지 않는다."""
        draft = check_commit(GOOD_COMMIT)
        self.assertEqual(f"{draft.title}\n\n{draft.body}", GOOD_COMMIT)
        self.assertEqual(draft.notes, [])

    def test_decoration_is_removed(self):
        """코드 블록 표시와 앞에 붙은 인사말을 지운다."""
        for text in (
            f"```\n{GOOD_COMMIT}\n```",
            f"커밋 메시지입니다.\n\n```text\n{GOOD_COMMIT}\n```",
            GOOD_COMMIT.replace("feat: 인사말 추가", "**feat: 인사말 추가.**"),
        ):
            with self.subTest(text=text):
                draft = check_commit(text)
                self.assertEqual(f"{draft.title}\n\n{draft.body}", GOOD_COMMIT)

    def test_title_length(self):
        """72자까지는 그대로 두고, 넘으면 자르고 알려 준다."""
        exact = "feat: " + "가" * 66
        self.assertEqual(check_commit(exact).title, exact)
        for text in (exact + "가", "feat: " + "긴 제목 " * 30):
            with self.subTest(text=text):
                draft = check_commit(text)
                self.assertLessEqual(len(draft.title), 72)
                self.assertIn("잘랐습니다", draft.notes[0])

    def test_recommended_length(self):
        """50자를 넘으면 자르지 않고 알려만 준다."""
        title = "feat: " + "가" * 50
        draft = check_commit(title)
        self.assertEqual(draft.title, title)
        self.assertIn("권장", draft.notes[0])

    def test_body(self):
        """본문은 없어도 되고, 있으면 불릿을 맞춘다."""
        self.assertEqual(check_commit("fix: 오류 수정").body, "")
        self.assertEqual(check_commit("fix: 오류 수정\n\n* 고침").body, "- 고침")
        self.assertEqual(check_commit("fix: 오류 수정\n\n고침").body, "- 고침")

    def test_missing_type(self):
        """제목에 종류가 없으면 알려 준다."""
        draft = check_commit("인사말 추가")
        self.assertEqual(draft.title, "인사말 추가")
        self.assertIn("종류", draft.notes[0])

    def test_style_type(self):
        """팀 컨벤션에 있는 style도 올바른 종류로 받아들인다."""
        self.assertEqual(check_commit("style: apply maple theme").notes, [])


class CheckPrTest(unittest.TestCase):
    def test_good_pr_is_kept(self):
        """규칙에 맞는 글은 바꾸지 않는다."""
        draft = check_pr(GOOD_PR)
        self.assertEqual(f"{draft.title}\n\n{draft.body}", GOOD_PR)
        self.assertEqual(draft.notes, [])

    def test_title_length(self):
        """제목을 80자 이내로 자른다."""
        draft = check_pr(GOOD_PR.replace("인사말 추가", "가" * 100))
        self.assertEqual(len(draft.title), 80)

    def test_section_names_are_fixed(self):
        """제목 모양이 조금 달라도 정해진 모양으로 맞춘다."""
        text = GOOD_PR.replace("## Why", "### why (변경 배경)")
        text = text.replace("## What", "**What:**")
        self.assertEqual(check_pr(text).body, check_pr(GOOD_PR).body)

    def test_missing_section(self):
        """빠진 제목을 넣고, 직접 쓰라고 알려 준다."""
        text = GOOD_PR.split("## How to Test")[0]
        draft = check_pr(text)
        self.assertTrue(draft.body.endswith(f"## How to Test\n{PLACEHOLDER}"))
        self.assertTrue(any("How to Test" in note for note in draft.notes))

    def test_text_outside_sections_is_kept(self):
        """제목 없이 쓴 글도 버리지 않고 What에 넣는다."""
        draft = check_pr("feat: 인사말 추가\n\n인사말을 출력")
        self.assertIn("## What\n- 인사말을 출력", draft.body)
        for name in ("## Why", "## What", "## How to Test"):
            self.assertIn(name, draft.body)


if __name__ == "__main__":
    unittest.main()