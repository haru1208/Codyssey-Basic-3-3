"""main.py가 부품들을 올바른 순서로 연결하는지 검사하는 파일."""

import contextlib
import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import main
from gitgen.ai_client import AIError
from gitgen.git_collector import GitChanges

CHANGES = GitChanges(
    branch="feature/hello",
    files=["hello.py"],
    diff="diff --git a/hello.py b/hello.py\n+haru@example.com\n+줄1\n+줄2\n",
    scope="시험",
)
NO_CHANGES = GitChanges(branch="main", files=[], diff="", scope="시험")
COMMIT_ANSWER = "feat: 인사말 추가\n\n- 인사말을 출력 (hello.py)"


class MainTest(unittest.TestCase):
    def setUp(self):
        """진짜 Git과 Gemini 대신 가짜 결과를 쓴다."""
        self.collect = self.replace("main.collect_changes", CHANGES)
        self.collect_branch = self.replace("main.collect_branch_changes", CHANGES)
        self.ask_ai = self.replace("main.ask_ai", COMMIT_ANSWER)
        key = patch.dict(os.environ, {"AI_API_KEY": "fake-key"})
        key.start()
        self.addCleanup(key.stop)

    def replace(self, name, result):
        """이름에 해당하는 기능을 가짜로 바꾼다."""
        patcher = patch(name, return_value=result)
        self.addCleanup(patcher.stop)
        return patcher.start()

    def run_main(self, *argv):
        """프로그램을 실행하고 화면에 나온 글을 돌려준다."""
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            main.main(argv)
        return output.getvalue()

    def test_commit(self):
        """commit은 AI를 한 번 부르고 커밋 메시지를 보여 준다."""
        output = self.run_main("commit")
        self.ask_ai.assert_called_once()
        self.assertIn("--- Commit Message ---\n" + COMMIT_ANSWER, output)
        self.assertIn("호출 1회", output)

    def test_pr(self):
        """pr은 기준 브랜치와 비교하고 세 제목을 모두 보여 준다."""
        output = self.run_main("pr", "--base", "develop")
        self.collect_branch.assert_called_once_with("develop")
        self.ask_ai.assert_called_once()
        for text in ("--- PR Title ---", "## Why", "## What", "## How to Test"):
            self.assertIn(text, output)

    def test_no_changes(self):
        """변경 사항이 없으면 AI를 부르지 않고 끝낸다."""
        self.collect.return_value = NO_CHANGES
        self.assertIn("변경 사항이 없습니다", self.run_main("commit"))
        self.ask_ai.assert_not_called()

    def test_options_are_passed(self):
        """모델, temperature, max_tokens를 옵션으로 바꿀 수 있다."""
        self.run_main(
            "commit", "--model", "m", "--temperature", "1", "--max-tokens", "9"
        )
        options = self.ask_ai.call_args.kwargs
        self.assertEqual(options["model"], "m")
        self.assertEqual(options["temperature"], 1)
        self.assertEqual(options["max_tokens"], 9)

    def test_safe_mode_on(self):
        """안전 모드는 기본으로 켜져 있고, 변경 이유까지 가린다."""
        self.run_main("commit", "--reason", "me@example.com 요청", "--max-lines", "3")
        prompt = self.ask_ai.call_args.args[0]
        self.assertNotIn("@example.com", prompt)
        self.assertIn("줄1", prompt)
        self.assertNotIn("줄2", prompt)
        self.assertIn("<note>", prompt)

    def test_safe_mode_off(self):
        """안전 모드를 끄면 경고하고 그대로 보낸다."""
        output = self.run_main("commit", "--no-safe-mode")
        self.assertIn("[WARN]", output)
        self.assertIn("haru@example.com", self.ask_ai.call_args.args[0])

    def test_dry_run(self):
        """미리 보기는 키가 없어도 되고, AI를 부르지 않는다."""
        with patch.dict(os.environ, {"AI_API_KEY": ""}):
            safe = self.run_main("commit", "--dry-run")
            unsafe = self.run_main("commit", "--dry-run", "--no-safe-mode")
        self.ask_ai.assert_not_called()
        self.assertIn("[EMAIL]", safe)
        self.assertNotIn("haru@example.com", safe)
        self.assertIn("haru@example.com", unsafe)

    def test_convention(self):
        """컨벤션 파일의 내용을 AI에게 줄 규칙에 넣는다."""
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "team.md"
            path.write_text("- 영어로 쓴다.", encoding="utf-8")
            output = self.run_main("commit", "--convention", str(path))
        self.assertIn("팀 컨벤션 적용", output)
        self.assertIn("- 영어로 쓴다.", self.ask_ai.call_args.kwargs["system"])

    def test_errors_are_shown(self):
        """키가 없거나 AI 호출이 실패하면 이유를 알려 준다."""
        self.ask_ai.side_effect = AIError("연결 실패")
        with self.assertRaisesRegex(SystemExit, "연결 실패"):
            self.run_main("commit")
        with patch.dict(os.environ, {"AI_API_KEY": ""}):
            with self.assertRaisesRegex(SystemExit, "AI_API_KEY"):
                self.run_main("commit")

    def test_wrong_option(self):
        """범위를 벗어난 값은 받지 않는다."""
        for option, value in (
            ("--temperature", "3"),
            ("--max-lines", "0"),
            ("--convention", "no-such-file.md"),
        ):
            with self.subTest(option=option):
                with contextlib.redirect_stderr(io.StringIO()):
                    with self.assertRaises(SystemExit):
                        self.run_main("commit", option, value)


if __name__ == "__main__":
    unittest.main()