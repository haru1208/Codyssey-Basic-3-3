"""Gemini API에 부탁하는 글을 보내고 답을 받아 오는 파일."""

import json
import os
import urllib.error
import urllib.request

API_URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
TIMEOUT_SECONDS = 120

DEFAULT_MODEL = "gemini-3.1-flash-lite"
DEFAULT_TEMPERATURE = 0.3
DEFAULT_MAX_TOKENS = 2048

ERROR_HINTS = {
    400: "요청 내용이나 API 키가 올바르지 않습니다.",
    401: "API 키 인증에 실패했습니다.",
    403: "API 키에 사용 권한이 없습니다.",
    404: "모델 이름을 찾을 수 없습니다.",
    429: "요청 한도를 넘었습니다. 잠시 뒤 다시 실행해 주세요.",
}


class AIError(Exception):
    """AI에게 답을 받지 못했을 때 쓰는 오류."""


def get_api_key():
    """환경변수에서 API 키를 읽는다."""
    key = os.environ.get("AI_API_KEY", "").strip()
    if not key:
        raise AIError(
            "AI_API_KEY 환경변수가 설정되지 않았습니다.\n"
            '예) $env:AI_API_KEY = "YOUR_KEY"'
        )
    if not (key.isascii() and key.isprintable()):
        raise AIError("AI_API_KEY에 잘못된 글자가 있습니다. 키를 다시 넣어 주세요.")
    return key


def build_request(key, system, prompt, model, temperature, max_tokens):
    """Gemini에 보낼 요청서를 만든다."""
    body = {
        "model": model,
        "system_instruction": system,
        "input": prompt,
        "generation_config": {
            "temperature": temperature,
            "max_output_tokens": max_tokens,
        },
        "store": False,  # 다음 대화에 이어 쓰지 않으므로 서버에 저장하지 않게 한다.
    }
    return urllib.request.Request(
        API_URL,
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-goog-api-key": key},
        method="POST",
    )


def read_error(error):
    """실패한 응답에서 상태 코드와 이유를 꺼내 안내문을 만든다."""
    hint = ERROR_HINTS.get(error.code, "AI 서버에서 요청을 처리하지 못했습니다.")
    try:
        data = json.loads(error.read())
        if isinstance(data, list):  # 목록으로 한 번 더 감싸서 올 때가 있다.
            data = data[0]
        detail = data["error"]["message"]
    except (ValueError, LookupError, TypeError, OSError):
        detail = "자세한 이유를 받지 못했습니다."
    return f"API 호출 실패 ({error.code}): {hint}\n상세: {detail}"


def read_answer(data):
    """성공한 응답에서 AI가 쓴 글만 꺼낸다."""
    if data.get("status") == "incomplete":
        raise AIError("답이 중간에 잘렸습니다. --max-tokens 값을 늘려 주세요.")

    text = ""
    for step in data.get("steps", []):
        if step.get("type") == "model_output":
            for part in step.get("content", []):
                text += part.get("text", "")

    if not text.strip():
        raise AIError("AI가 빈 답을 보냈습니다. 다시 실행해 주세요.")
    return text.strip()


def ask_ai(
    prompt,
    system="",
    model=DEFAULT_MODEL,
    temperature=DEFAULT_TEMPERATURE,
    max_tokens=DEFAULT_MAX_TOKENS,
):
    """Gemini를 한 번 호출하고 답을 돌려준다."""
    request = build_request(
        get_api_key(), system, prompt, model, temperature, max_tokens
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            data = json.load(response)
    except urllib.error.HTTPError as error:
        raise AIError(read_error(error)) from error
    except TimeoutError as error:
        raise AIError(f"{TIMEOUT_SECONDS}초 안에 답을 받지 못했습니다.") from error
    except urllib.error.URLError as error:
        raise AIError(f"네트워크 연결에 실패했습니다: {error.reason}") from error
    except (OSError, ValueError) as error:
        raise AIError(f"응답을 읽지 못했습니다: {error}") from error
    return read_answer(data)


if __name__ == "__main__":
    print(f"[INFO] AI API 요청 중... (모델: {DEFAULT_MODEL})")
    try:
        print(ask_ai("커밋 메시지가 무엇인지 한 문장으로 설명해 주세요."))
    except AIError as error:
        raise SystemExit(f"[ERROR] {error}")