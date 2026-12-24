# 커밋과 PR 작성 규칙

Codyssey-Basic-1-2 저장소의 커밋 20개를 보고 정리한 규칙이다.
이 저장소에는 PR이 없어서, PR 규칙은 새로 정했다.

## 공통

- 제목과 본문을 모두 영어로 쓴다.
- 제목은 "type: verb ..." 형식으로 쓴다.
- type 뒤는 add, write, connect 같은 소문자 동사 원형으로 시작한다.
- 범위(scope)를 괄호로 적지 않는다.
- type은 아래 다섯 가지 중에서 고른다.
  - feat: 새 기능을 추가했을 때
  - fix: 잘못된 동작이나 표시를 고쳤을 때
  - style: 색, 아이콘, 배치처럼 화면의 모양을 바꿨을 때
  - docs: 문서만 바꿨을 때
  - chore: 설정 파일만 바꿨을 때

## 커밋

- 제목 한 줄만 쓰고 본문은 쓰지 않는다.

## PR

- 각 항목은 짧은 문장 하나로 쓴다.
- How to Test의 불릿은 "- [ ] "로 시작하는 체크리스트로 쓴다.

## 예시

- feat: add player count and play time filters
- fix: use site font in textarea
- docs: write project README
- chore: add Vercel SPA rewrite config
