
import os
import json
import urllib.request
import urllib.parse
from datetime import datetime, timedelta, timezone

TOKEN = os.environ["SLACK_BOT_TOKEN"]
TEST_USER_ID = os.environ["TEST_USER_ID"]
QUICK_TEST = os.getenv("QUICK_TEST") == "true"

KST = timezone(timedelta(hours=9))


# Slack API 통신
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


now = datetime.now(KST)

# 테스트 모드
if QUICK_TEST:
    send_at = now + timedelta(minutes=1)
    deadline = send_at + timedelta(hours=2)
    title = "[테스트 - 데일리 미션 알림]"

# 정규 알림 모드
else:
    if now.weekday() >= 5:
        print("주말에는 알림을 예약하지 않습니다.")
        raise SystemExit(0)

    send_at = now.replace(
        hour=22, minute=0, second=0, microsecond=0
    )

    if send_at <= now:
        print("오늘의 알림 시간이 이미 지났습니다.")
        raise SystemExit(0)

    deadline = send_at + timedelta(hours=2)
    title = "[데일리 미션 알림]"


# 테스트 사용자와 DM 열기
dm = slack_api("conversations.open", {
    "users": TEST_USER_ID
})

channel = dm["channel"]["id"]


# 알림 메시지 구성
message = (
    f"*{title}*\n\n"
    "데일리 미션 마감 2시간 전입니다.\n\n"
    "업무: 데일리 미션 수행 및 제출\n"
    f"마감: {deadline:%Y-%m-%d %H:%M} (한국 시간)\n\n"
    "마감 시간까지 미션을 완료해주세요."
)

if QUICK_TEST:
    message += "\n\n※ 실제 마감이 아닌 테스트입니다."


# 중복 예약 확인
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
            print("이미 예약된 알림입니다.")
            raise SystemExit(0)

    cursor = result.get(
        "response_metadata", {}
    ).get("next_cursor", "")

    if not cursor:
        break


# DM 예약 발송
slack_api("chat.scheduleMessage", {
    "channel": channel,
    "text": message,
    "post_at": int(send_at.timestamp())
})

print("데일리 미션 예약 성공")
print("알림 시간:", send_at)
print("마감 시간:", deadline)
