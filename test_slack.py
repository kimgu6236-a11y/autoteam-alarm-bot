
import os
import json
import urllib.request
import urllib.parse

# GitHub Secrets에서 인증 정보 불러오기
TOKEN = os.environ["SLACK_BOT_TOKEN"]
CHANNEL_ID = os.environ["SLACK_CHANNEL_ID"]
TEST_USER_ID = os.environ["TEST_USER_ID"]


# Slack API 통신 함수
def slack_api(method, params=None, get=False):
    url = "https://slack.com/api/" + method
    data = urllib.parse.urlencode(params or {}).encode()

    if get:
        url += "?" + data.decode()
        data = None

    request = urllib.request.Request(
        url,
        data=data,
        headers={
            "Authorization": "Bearer " + TOKEN
        }
    )

    with urllib.request.urlopen(request, timeout=30) as response:
        result = json.loads(response.read())

    if not result.get("ok"):
        raise RuntimeError(
            method + ": " + result.get("error", "unknown_error")
        )

    return result


# 1. Slack 연결 확인
slack_api("auth.test")
print("Slack API 연결 성공")

# 2. 지정된 채널 읽기 확인
slack_api("conversations.history", {
    "channel": CHANNEL_ID,
    "limit": 1
}, get=True)

print("채널 읽기 성공")

# 3. 테스트용 개인 DM 열기
dm = slack_api("conversations.open", {
    "users": TEST_USER_ID
})

# 4. 테스트 메시지 전송
slack_api("chat.postMessage", {
    "channel": dm["channel"]["id"],
    "text": "알림 봇 연결 테스트에 성공했습니다."
})

print("DM 발송 성공")
