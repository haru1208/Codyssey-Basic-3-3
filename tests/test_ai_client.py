"""ai_client.py가 요청과 응답, 오류를 제대로 다루는지 검사하는 파일."""

import io
import json
import os
import unittest
import urllib.error
from email.message import Message
from unittest.mock import patch

from gitgen.ai_client import AIError, ask_ai


def make_answer(text, status="completed"):
    """Gemini가 보낼 응답을 흉내 낸다."""
    data = {
        "status": status,
        "steps": [
            {"type": "thought", "signature": "abc"},
            {"type": "model_output", "content": [{"type": "text", "text": text}]},
        ],
    }
    return io.BytesIO(json.dumps(data).encode("utf-8"))


# 진짜 서버 대신 가짜 응답을 써서, 테스트할 때는 요청 횟수를 쓰지 않는다.
@patch.dict(os.environ, {"AI_API_KEY": "fake-key"})
@patch("urllib.request.urlopen")
class AskAITest(unittest.TestCase):
    def test_request_and_answer(self, urlopen):
        """옵션과 키를 담아 한 번만 요청하고, 답을 돌려준다."""
        urlopen.return_value = make_answer(" 안녕하세요 \n")
        answer = ask_ai("질문", "규칙", "my-model", 0.7, 100)
        self.assertEqual(answer, "안녕하세요")
        urlopen.assert_called_once()

        request = urlopen.call_args.args[0]
        body = json.loads(request.data)
        self.assertEqual(request.get_header("X-goog-api-key"), "fake-key")
        self.assertEqual(body["model"], "my-model")
        self.assertEqual(body["input"], "질문")
        self.assertEqual(body["system_instruction"], "규칙")
        self.assertEqual(
            body["generation_config"],
            {"temperature": 0.7, "max_output_tokens": 100},
        )

    def test_bad_key(self, urlopen):
        """키가 없거나 특수문자가 섞이면 요청하지 않고 알려 준다."""
        for key in ("", "\x16"):
            with self.subTest(key=key), patch.dict(os.environ, {"AI_API_KEY": key}):
                with self.assertRaisesRegex(AIError, "AI_API_KEY"):
                    ask_ai("질문")
        urlopen.assert_not_called()

    def test_http_error(self, urlopen):
        """서버가 거절하면 상태 코드와 이유를 알려 준다."""
        message = '{"error": {"message": "quota exceeded"}}'
        for text in (message, f"[{message}]"):
            with self.subTest(text=text):
                detail = io.BytesIO(text.encode("utf-8"))
                urlopen.side_effect = urllib.error.HTTPError(
                    "url", 429, "", Message(), detail
                )
                with self.assertRaisesRegex(AIError, "(?s)429.*quota exceeded"):
                    ask_ai("질문")

    def test_network_error(self, urlopen):
        """인터넷 연결 실패와 시간 초과를 구분해서 알려 준다."""
        cases = [
            (urllib.error.URLError("no internet"), "네트워크"),
            (TimeoutError(), "초 안에"),
        ]
        for error, message in cases:
            with self.subTest(message=message):
                urlopen.side_effect = error
                with self.assertRaisesRegex(AIError, message):
                    ask_ai("질문")

    def test_unusable_answer(self, urlopen):
        """잘린 답과 빈 답은 쓰지 않고 알려 준다."""
        cases = [
            (make_answer("잘린 글", status="incomplete"), "max-tokens"),
            (make_answer(""), "빈 답"),
        ]
        for response, message in cases:
            with self.subTest(message=message):
                urlopen.return_value = response
                with self.assertRaisesRegex(AIError, message):
                    ask_ai("질문")


if __name__ == "__main__":
    unittest.main()