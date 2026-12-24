"""safety.py가 비밀 정보를 가리고 보내는 양을 줄이는지 검사하는 파일."""

import unittest

from gitgen.safety import make_safe, mask_secrets

# 진짜 키가 아니라, 모양만 비슷하게 이어 붙인 가짜 값이다.
FAKE_GOOGLE_KEY = "AIza" + "x" * 35
FAKE_GITHUB_KEY = "ghp_" + "x" * 36


def make_diff(file_count, lines_per_file):
    """시험용 diff를 만든다."""
    text = ""
    for number in range(file_count):
        text += f"diff --git a/{number}.txt b/{number}.txt\n"
        text += "+내용\n" * (lines_per_file - 1)
    return text


class MaskSecretsTest(unittest.TestCase):
    def test_secrets_are_hidden(self):
        """비밀 정보가 결과에 남지 않는다."""
        cases = [
            (f'+key = "{FAKE_GOOGLE_KEY}"', FAKE_GOOGLE_KEY),
            (f"+{FAKE_GITHUB_KEY}", FAKE_GITHUB_KEY),
            ('+password = "my pass"', "my pass"),
            ('+{"password": "abcd1234"}', "abcd1234"),
            ("+DB_PASSWORD=abcd1234", "abcd1234"),
            ("+  password: abcd1234", "abcd1234"),
            ("+https://haru:abcd1234@example.com", "abcd1234"),
            ("+haru@example.com", "haru@example.com"),
            ("+010-1234-5678", "010-1234-5678"),
            ("+990101-1234567", "990101-1234567"),
        ]
        for line, secret in cases:
            with self.subTest(line=line):
                masked, count = mask_secrets(line)
                self.assertNotIn(secret, masked)
                self.assertTrue(masked.startswith("+"))
                self.assertGreaterEqual(count, 1)

    def test_private_key_is_hidden(self):
        """여러 줄로 된 키 파일 내용도 가리고, 뒤의 내용은 남긴다."""
        text = (
            "+-----BEGIN RSA PRIVATE KEY-----\n"
            "+abcd1234\n"
            "+-----END RSA PRIVATE KEY-----\n"
            "+다음 줄\n"
        )
        masked, count = mask_secrets(text)
        self.assertEqual(masked, "+[PRIVATE_KEY]\n+다음 줄\n")
        self.assertEqual(count, 1)

    def test_normal_code_is_kept(self):
        """평범한 코드는 바꾸지 않는다."""
        text = (
            '+api_key = os.environ.get("AI_API_KEY")\n'
            "+max_tokens = 1024\n"
            '+print("안녕하세요")\n'
            "+total = 2026 - 12\n"
        )
        self.assertEqual(mask_secrets(text), (text, 0))


class MakeSafeTest(unittest.TestCase):
    def test_small_diff_is_kept(self):
        """제한보다 작으면 그대로 보낸다."""
        diff = make_diff(file_count=2, lines_per_file=5)
        safe = make_safe(diff)
        self.assertEqual(safe.text, diff)
        self.assertEqual((safe.sent_files, safe.sent_lines), (2, 10))

    def test_file_limit(self):
        """기본값은 파일 10개까지만 보낸다."""
        safe = make_safe(make_diff(file_count=12, lines_per_file=3))
        self.assertEqual((safe.sent_files, safe.total_files), (10, 12))
        self.assertEqual((safe.sent_lines, safe.total_lines), (30, 36))

    def test_line_limit(self):
        """기본값은 200줄까지만 보낸다."""
        safe = make_safe(make_diff(file_count=1, lines_per_file=300))
        self.assertEqual((safe.sent_lines, safe.total_lines), (200, 300))

    def test_limits_can_be_changed(self):
        """파일 수와 줄 수 제한을 바꿀 수 있다."""
        diff = make_diff(file_count=5, lines_per_file=10)
        safe = make_safe(diff, max_files=3, max_lines=15)
        self.assertEqual((safe.sent_files, safe.sent_lines), (2, 15))


if __name__ == "__main__":
    unittest.main()