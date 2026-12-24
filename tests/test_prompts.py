"""prompts.py가 규칙과 자료를 빠짐없이 담는지 검사하는 파일."""

import unittest

from gitgen.prompts import DEFAULT_STYLES, build_prompt, build_rules


class BuildRulesTest(unittest.TestCase):
    def test_commit_rules(self):
        """커밋 규칙에 제목 길이 제한과 기본 스타일이 들어 있다."""
        rules = build_rules("commit")
        for text in ("50자", "72자", "한국어로 쓴다"):
            with self.subTest(text=text):
                self.assertIn(text, rules)
        self.assertNotIn("## Why", rules)

    def test_pr_rules(self):
        """PR 규칙에 제목 길이 제한과 필수 제목 세 개가 들어 있다."""
        rules = build_rules("pr")
        for text in ("80자", "## Why", "## What", "## How to Test"):
            with self.subTest(text=text):
                self.assertIn(text, rules)

    def test_convention_replaces_style(self):
        """컨벤션이 있으면 기본 스타일 대신 넣고, 길이 제한은 남긴다."""
        rules = build_rules("commit", "- 영어로 쓴다.\n")
        self.assertIn("72자", rules)
        self.assertNotIn(DEFAULT_STYLES["commit"], rules)
        self.assertNotIn("한국어로 쓴다", rules)
        self.assertTrue(rules.endswith("- 영어로 쓴다.\n"))


class BuildPromptTest(unittest.TestCase):
    def test_basic_parts(self):
        """브랜치, 파일 목록, 변경 내용을 담고, 없는 항목은 뺀다."""
        prompt = build_prompt("main", ["a.py", "b.py"], "+새 줄\n")
        self.assertIn("<branch>\nmain\n</branch>", prompt)
        self.assertIn("<files>\na.py\nb.py\n</files>", prompt)
        self.assertIn("<diff>\n+새 줄\n</diff>", prompt)
        self.assertNotIn("<reason>", prompt)
        self.assertNotIn("<note>", prompt)

    def test_optional_parts(self):
        """변경 이유와, 일부만 담았다는 안내를 넣을 수 있다."""
        prompt = build_prompt(
            "main", ["a.py"], "+새 줄\n", reason="속도 개선", shortened=True
        )
        self.assertIn("<reason>\n속도 개선\n</reason>", prompt)
        self.assertIn("일부만 담았다", prompt)


if __name__ == "__main__":
    unittest.main()