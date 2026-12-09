
import os
import json
import urllib.request
import urllib.parse
from datetime import datetime, timedelta, timezone

TOKEN = os.environ["SLACK_BOT_TOKEN"]
CHANNEL_ID = os.environ["SLACK_CHANNEL_ID"]

KST = timezone(timedelta(hours=9))


# Slack API 통신
def slack_api(method, params=None):
    query = urllib.parse.urlencode(params or {})

    request = urllib.request.Request(
        "https://slack.com/api/" + method + "?" + query,
        headers={"Authorization": "Bearer " + TOKEN}
    )

    with urllib.request.urlopen(request, timeout=30) as response:
        result = json.loads(response.read())

    if not result.get("ok"):
        raise RuntimeError(
            method + ": " + result.get("error", "unknown_error")
        )

    return result


# 지정된 시간 범위의 채팅 수집
def collect_messages(oldest, latest):
    messages = {}
    cursor = ""

    while True:
        params = {
            "channel": CHANNEL_ID,
            "oldest": str(oldest),
            "latest": str(latest),
            "limit": 100
        }

        if cursor:
            params["cursor"] = cursor

        result = slack_api(
            "conversations.history", params
        )

        for msg in result.get("messages", []):

            # 봇과 앱이 작성한 메시지 제외
            if msg.get("bot_id") or msg.get("app_id"):
                continue

            if msg.get("subtype") == "bot_message":
                continue

            # 사용자 메시지만 수집
            if not msg.get("user"):
                continue

            # 입장, 퇴장 등 시스템 메시지 제외
            if msg.get("subtype") not in (
                None, "file_share", "me_message"
            ):
                continue

            text = msg.get("text", "").strip()

            if not text:
                continue

            ts = msg["ts"]

            # 메시지 ID 기준 중복 제거
            messages[ts] = {
                "id": ts,
                "user": msg["user"],
                "text": text,
                "time": datetime.fromtimestamp(
                    float(ts), KST
                ).isoformat(),
                "edited": msg.get(
                    "edited", {}
                ).get("ts")
            }

        cursor = result.get(
            "response_metadata", {}
        ).get("next_cursor", "")

        if not cursor:
            if result.get("has_more"):
                raise RuntimeError("채팅 수집이 완료되지 않았습니다.")
            break

    # 오래된 메시지부터 정렬
    return sorted(
        messages.values(),
        key=lambda msg: float(msg["id"])
    )



from bot_config import get_config, can_run


# 운영 기간 내 채팅 수집
def collect_operating_messages(config, diagnostic=False):
    now = datetime.now(KST)

    if now < config["start"]:
        print("운영 시작 전입니다.")
        return []

    if config["end"] is not None and now >= config["end"]:
        print("운영 기간이 종료되었습니다.")
        return []

    if not diagnostic and not can_run(config):
        print("봇이 비활성화되어 있습니다.")
        return []

    return collect_messages(
        config["start"].timestamp(),
        now.timestamp()
    )


# 채팅 수집 테스트
if __name__ == "__main__":
    config = get_config()

    messages = collect_operating_messages(
        config, diagnostic=True
    )

    print("운영 시작:", config["start"])
    print("운영 종료:", config["end"])
    print("현재 시간:", datetime.now(KST))
    print("봇 활성화:", config["active"])
    print("수집된 메시지 수:", len(messages))
