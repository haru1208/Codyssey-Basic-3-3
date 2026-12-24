"""git_collector.py가 변경 사항을 제대로 모으는지 검사하는 파일."""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from gitgen.git_collector import GitError, collect_branch_changes, collect_changes


def git(*args):
    """시험용 폴더에서 Git 명령어를 실행한다."""
    subprocess.run(["git", *args], check=True, capture_output=True)


class TempRepoTest(unittest.TestCase):
    def setUp(self):
        """검사할 때마다 시험용 임시 저장소를 새로 만든다."""
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(temp.name)

        git("init", "-b", "main")
        git("config", "user.name", "tester")
        git("config", "user.email", "tester@example.com")
        Path("hello.txt").write_text("안녕\n", encoding="utf-8")
        git("add", ".")
        git("commit", "-m", "first")


class CollectChangesTest(TempRepoTest):
    def test_no_changes(self):
        """고친 것이 없으면 파일 목록과 변경 내용이 비어 있다."""
        changes = collect_changes()
        self.assertEqual(changes.files, [])
        self.assertEqual(changes.diff, "")

    def test_modified_file(self):
        """고친 파일의 전과 후 내용을 모은다."""
        Path("hello.txt").write_text("안녕하세요\n", encoding="utf-8")
        changes = collect_changes()
        self.assertEqual(changes.branch, "main")
        self.assertEqual(changes.files, ["hello.txt"])
        self.assertIn("-안녕\n", changes.diff)
        self.assertIn("+안녕하세요\n", changes.diff)

    def test_new_korean_file(self):
        """한글 이름으로 새로 만든 파일도 내용까지 모은다."""
        Path("새 파일.txt").write_text("새 내용\n", encoding="utf-8")
        changes = collect_changes()
        self.assertEqual(changes.files, ["새 파일.txt"])
        self.assertIn("+새 내용\n", changes.diff)

    def test_staged_only(self):
        """git add로 담은 것이 있으면 담은 변경만 모은다."""
        Path("hello.txt").write_text("안녕하세요\n", encoding="utf-8")
        git("add", "hello.txt")
        Path("memo.txt").write_text("담지 않은 메모\n", encoding="utf-8")
        changes = collect_changes()
        self.assertEqual(changes.files, ["hello.txt"])
        self.assertIn("+안녕하세요\n", changes.diff)
        self.assertNotIn("담지 않은 메모", changes.diff)

    def test_not_project_root(self):
        """프로젝트의 맨 위 폴더가 아니면 오류로 알려 준다."""
        Path("sub").mkdir()
        os.chdir("sub")
        with self.assertRaises(GitError):
            collect_changes()


class CollectBranchChangesTest(TempRepoTest):
    def test_committed_changes(self):
        """브랜치에서 커밋한 변경만 모은다."""
        git("switch", "-c", "feature/hello")
        Path("hello.txt").write_text("안녕하세요\n", encoding="utf-8")
        git("commit", "-am", "second")
        Path("memo.txt").write_text("커밋하지 않은 메모\n", encoding="utf-8")
        changes = collect_branch_changes("main")
        self.assertEqual(changes.branch, "feature/hello")
        self.assertEqual(changes.files, ["hello.txt"])
        self.assertIn("+안녕하세요\n", changes.diff)
        self.assertNotIn("커밋하지 않은 메모", changes.diff)

    def test_no_commits_in_branch(self):
        """커밋한 것이 없으면 커밋하지 않은 변경을 모은다."""
        Path("memo.txt").write_text("새 메모\n", encoding="utf-8")
        self.assertEqual(collect_branch_changes("main").files, ["memo.txt"])

    def test_unknown_base(self):
        """기준 브랜치가 없으면 --base 옵션을 안내한다."""
        with self.assertRaisesRegex(GitError, "--base"):
            collect_branch_changes("no-such-branch")


if __name__ == "__main__":
    unittest.main()