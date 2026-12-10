import os
import json
import urllib.request
import urllib.parse
from datetime import datetime, timedelta, timezone

from bot_config import get_config, can_run

TOKEN = os.environ["SLACK_BOT_TOKEN"]
CHANNEL_ID = os.environ["SLACK_CHANNEL_ID"]

KST = timezone(timedelta(hours=9))
REFERENCE_DAYS = 3


# Slack API 통신
def slack_api(method, params=None):

    query = urllib.parse.urlencode(params or {})

    request = urllib.request.Request(
        "https://slack.com/api/" + method + "?" + query,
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


# 스레드 답글 수집 (첫 항목인 원글은 제외)
def collect_replies(thread_ts):

    replies = []
    cursor = ""

    while True:
        params = {"channel": CHANNEL_ID, "ts": thread_ts, "limit": 100}

        if cursor:
            params["cursor"] = cursor

        result = slack_api("conversations.replies", params)
        replies.extend(
            m for m in result.get("messages", []) if m.get("ts") != thread_ts
        )
        cursor = result.get("response_metadata", {}).get("next_cursor", "")

        if not cursor:
            return replies


# 지정된 기간의 슬랙 메시지 수집
def collect_messages(oldest, latest):

    messages = {}
    cursor = ""

    while True:

        params = {
            "channel": CHANNEL_ID,
            "oldest": str(oldest),
            "latest": str(latest),
            "inclusive": "true",
            "limit": 100
        }

        if cursor:
            params["cursor"] = cursor

        result = slack_api(
            "conversations.history", params
        )

        batch = list(result.get("messages", []))

        # 스레드 답글도 수집
        for parent in result.get("messages", []):
            if parent.get("reply_count"):
                batch.extend(collect_replies(parent["ts"]))

        for msg in batch:

            ts = msg.get("ts")
            text = msg.get("text", "").strip()

            if not ts or not text:
                continue

            if not oldest <= float(ts) < latest:
                continue

            is_bot = bool(
                msg.get("bot_id")
                or msg.get("bot_profile")
                or msg.get("app_id")
                or msg.get("subtype") == "bot_message"
            )

            if not is_bot:

                if not msg.get("user"):
                    continue

                if msg.get("subtype") not in (
                    None, "file_share", "me_message", "thread_broadcast"
                ):
                    continue

            messages[ts] = {
                "id": ts,
                "user": msg.get("user"),
                "bot_id": msg.get("bot_id"),
                "app_id": msg.get("app_id"),
                "source": "bot" if is_bot else "human",
                "text": text,
                "time": datetime.fromtimestamp(
                    float(ts), KST
                ).isoformat(),
                "edited": msg.get("edited", {}).get("ts")
            }

        cursor = result.get(
            "response_metadata", {}
        ).get("next_cursor", "")

        if not cursor:

            if result.get("has_more"):
                raise RuntimeError(
                    "채팅 수집이 완료되지 않았습니다."
                )

            break

    return sorted(
        messages.values(),
        key=lambda msg: float(msg["id"])
    )


# 운영 기간 및 이전 참고 메시지 분류
def collect_operating_messages(config, diagnostic=False):

    now = datetime.now(KST)
    start = config["start"]

    data = {
        "reference_bots": [],
        "reference_humans": [],
        "operating_messages": [],
        "previous_outputs": []
    }

    if now < start:
        return data

    if config["end"] is not None and now >= config["end"]:
        return data

    if not diagnostic and not can_run(config):
        return data

    reference_start = start - timedelta(
        days=REFERENCE_DAYS
    )

    messages = collect_messages(
        reference_start.timestamp(),
        now.timestamp()
    )

    for msg in messages:

        # 이전 운영 기간
        if float(msg["id"]) < start.timestamp():

            if msg["source"] == "bot":
                data["reference_bots"].append(msg)
            else:
                data["reference_humans"].append(msg)

        # 현재 운영 기간
        elif msg["source"] == "human":
            data["operating_messages"].append(msg)

        elif msg["source"] == "bot":
            data["previous_outputs"].append(msg)

    return data


# 채팅 수집 테스트
if __name__ == "__main__":

    config = get_config()

    data = collect_operating_messages(
        config, diagnostic=True
    )

    print("채팅 수집 성공")
    print("운영 시작:", config["start"])
    print("운영 종료:", config["end"])

    print(
        "이전 봇 메시지:",
        len(data["reference_bots"])
    )

    print(
        "이전 사람 메시지:",
        len(data["reference_humans"])
    )

    print(
        "현재 운영 메시지:",
        len(data["operating_messages"])
    )

    print(
        "현재 운영 기간 봇 메시지:",
        len(data["previous_outputs"])
    )
