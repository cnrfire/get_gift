# 앱테크 / 웹테크 자동 탐색 및 텔레그램 알림 봇

새로운 퀴즈·경품·기프티콘 이벤트를 자동으로 탐색하고, 정답 힌트와 응모 링크를 텔레그램으로 알려주는 Python 도구입니다.

## 1. 가상환경 활성화 (이미 `.venv` 생성 완료)
```powershell
.\.venv\Scripts\Activate.ps1
```

## 2. `.env` 파일 설정
`.env.example`을 복사해 `.env` 파일을 만들고 텔레그램 봇 토큰과 채팅 ID를 입력하세요.
```powershell
Copy-Item .env.example .env
```
- `TELEGRAM_BOT_TOKEN`: 텔레그램 `@BotFather`에서 발급받은 토큰
- `TELEGRAM_CHAT_ID`: 봇에게 메시지를 한 번 보낸 뒤 `https://api.telegram.org/bot<TOKEN>/getUpdates`에서 확인한 숫자 ID
- `GEMINI_API_KEY` (선택): 입력하면 본문에서 정답/혜택 요약을 추가로 추출합니다.

## 3. 실행 방법
```powershell
# 1) 텔레그램 연결 테스트
.\.venv\Scripts\python.exe -m src.main --test-telegram

# 2) 텔레그램 전송 없이 탐색 결과만 미리 보기 (Dry Run)
.\.venv\Scripts\python.exe -m src.main --dry-run

# 3) 1회 탐색 및 알림 전송
.\.venv\Scripts\python.exe -m src.main

# 4) 주기적 자동 감시 (POLL_INTERVAL_SECONDS 간격)
.\.venv\Scripts\python.exe -m src.main --loop
```

## 4. 탐색 대상 추가/수정
`sources.yaml` 파일에 RSS 피드나 HTML 이벤트 게시판 URL을 추가/수정하면 자동으로 대상을 탐색합니다.
