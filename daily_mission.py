
import os
import json
import urllib.request
import urllib.parse
from datetime import datetime, timedelta, timezone

TOKEN = os.environ["SLACK_BOT_TOKEN"]
TEST_USER_ID = os.environ["TEST_USER_ID"]

KST = timezone(timedelta(hours=9))


# Slack API 통신 함수
def slack_api(method, params=None):
    request = urllib.request.Request(
        "https://slack.com/api/" + method,
        data=urllib.parse.urlencode(params or {}).encode(),
        headers={"Authorization": "Bearer " + TOKEN}
    )

    with urllib.request.urlopen(request, timeout=30) as response:
        result = json.loads(response.read())

    if not result.get("ok"):
        raise RuntimeError(method + ": " + result["error"])

    return result


# 다음 평일 오전 10시 계산
now = datetime.now(KST)
send_at = now.replace(
    hour=10, minute=0, second=0, microsecond=0
)

while send_at <= now + timedelta(minutes=1) or send_at.weekday() >= 5:
    send_at += timedelta(days=1)

deadline = send_at.replace(hour=12)

# 1분 뒤 발송 테스트
if os.getenv("QUICK_TEST") == "true":
    send_at = now + timedelta(minutes=1)
    deadline = send_at + timedelta(hours=2)

# 테스트용 DM 열기
dm = slack_api("conversations.open", {
    "users": TEST_USER_ID
})

channel = dm["channel"]["id"]

# 알림 메시지 구성
message = (
    "*[데일리 미션 알림]*\n\n"
    "데일리 미션 마감 2시간 전입니다.\n\n"
    "업무: 데일리 미션 수행 및 제출\n"
    f"마감: {deadline:%Y-%m-%d %H:%M} (한국 시간)\n\n"
    "마감 시간까지 미션을 완료해주세요."
)

# 기존 예약 확인
cursor = ""

while True:
    result = slack_api("chat.scheduledMessages.list", {
        "channel": channel,
        "limit": 100,
        "cursor": cursor
    })

    for item in result.get("scheduled_messages", []):
        if (
            int(item["post_at"]) == int(send_at.timestamp())
            and item.get("text") == message
        ):
            print("이미 예약된 데일리 미션입니다.")
            raise SystemExit(0)

    cursor = result.get(
        "response_metadata", {}
    ).get("next_cursor", "")

    if not cursor:
        break

# 데일리 미션 알림 예약
slack_api("chat.scheduleMessage", {
    "channel": channel,
    "text": message,
    "post_at": int(send_at.timestamp())
})

print("데일리 미션 예약 성공")
print("알림 시간:", send_at)
print("마감 시간:", deadline)
