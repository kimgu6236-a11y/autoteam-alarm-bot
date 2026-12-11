import os
import json
import urllib.request
import urllib.parse
from datetime import datetime, timedelta, timezone

from bot_config import get_config, can_run

TOKEN = os.environ["SLACK_BOT_TOKEN"]
CHANNEL_ID = os.environ["SLACK_CHANNEL_ID"]
# 읽기만 하는 추가 채널 (여기에는 메시지를 보내지 않음)
SOURCE_CHANNEL_ID = os.getenv("SOURCE_CHANNEL_ID", "")

KST = timezone(timedelta(hours=9))
REFERENCE_DAYS = 3
# 체크와 따봉만 완료로 취급합니다. 👀 등 다른 반응이나 반응 없음은 미완료입니다.
COMPLETION_REACTIONS = {
    "white_check_mark", "heavy_check_mark", "ballot_box_with_check",
    "+1", "thumbsup"
}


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
def collect_replies(channel, thread_ts):

    replies = []
    cursor = ""

    while True:
        params = {"channel": channel, "ts": thread_ts, "limit": 100}

        if cursor:
            params["cursor"] = cursor

        result = slack_api("conversations.replies", params)
        replies.extend(
            m for m in result.get("messages", []) if m.get("ts") != thread_ts
        )
        cursor = result.get("response_metadata", {}).get("next_cursor", "")
        if not cursor:
            if result.get("has_more"):
                raise RuntimeError("스레드 수집이 완료되지 않았습니다.")
            return replies


# 이모지 반응 및 실제 반응 사용자 수집
def collect_reactions(channel, msg):
    reactions = msg.get("reactions") or []

    # Slack이 사용자 목록 일부만 반환한 체크 반응은 상세 조회합니다.
    if any(
        r.get("name", "").split("::")[0] in COMPLETION_REACTIONS
        and r.get("count", 0) > len(set(r.get("users") or []))
        for r in reactions
    ):
        result = slack_api("reactions.get", {
            "channel": channel, "timestamp": msg["ts"], "full": "true"
        })
        # 상세 조회 결과도 모든 사용자를 제공한다고 보장되지 않습니다.
        # 최신 응답을 사용하고, 확인할 수 없는 사용자 ID는 추정하지 않습니다.
        reactions = result.get("message", {}).get("reactions") or []

    normalized = []
    for reaction in reactions:
        users = sorted(set(reaction.get("users") or []))
        normalized.append({
            "name": reaction.get("name", "").split("::")[0],
            "users": users,
            "count": reaction.get("count", len(users))
        })
    return normalized


# 체크 반응의 사용자 목록이 불완전한지 확인
def incomplete_check_users(reactions):
    return any(
        r["name"] in COMPLETION_REACTIONS and r["count"] > len(r["users"])
        for r in reactions
    )


# 체크 개수로 사용자를 추정하지 않고 실제 확인된 사용자만 반환합니다.
def completion_users(reactions):
    return sorted({
        user for reaction in reactions
        if reaction["name"] in COMPLETION_REACTIONS
        for user in reaction["users"]
    })


# 지정된 기간의 슬랙 메시지 수집
def collect_messages(channel, oldest, latest):

    messages = {}
    cursor = ""

    while True:

        params = {
            "channel": channel,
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
                batch.extend(collect_replies(channel, parent["ts"]))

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

            # 같은 메시지가 스레드와 채널에 중복 등장해도 한 번만 처리
            if ts in messages:
                continue
            reactions = collect_reactions(channel, msg)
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
                "edited": msg.get("edited", {}).get("ts"),
                "thread_ts": msg.get("thread_ts"),
                "reactions": reactions,
                "completed_by": completion_users(reactions),
                "check_users_incomplete": incomplete_check_users(reactions)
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
        CHANNEL_ID, reference_start.timestamp(), now.timestamp()
    )

    # 추가 채널에서는 사람 메시지만 합칩니다.
    if SOURCE_CHANNEL_ID and SOURCE_CHANNEL_ID != CHANNEL_ID:
        extra = collect_messages(
            SOURCE_CHANNEL_ID, reference_start.timestamp(), now.timestamp()
        )
        print("추가 채널 사람 메시지 수:", sum(m["source"] == "human" for m in extra))
        messages = sorted(
            messages + [m for m in extra if m["source"] == "human"],
            key=lambda msg: float(msg["id"])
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

    # 실제 사용자 목록 누락 여부만 기록 (ID 및 채팅 원문은 출력하지 않음)
    incomplete = sum(
        bool(m.get("check_users_incomplete"))
        for group in data.values() for m in group
    )
    print("체크 반응 사용자 목록 불완전 메시지 수:", incomplete)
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

    all_messages = [msg for messages in data.values() for msg in messages]
    print("체크 반응이 확인된 메시지 수:", sum(bool(m["completed_by"]) for m in all_messages))
    print("확인된 체크 반응 사용자 수(메시지별 합계):", sum(len(m["completed_by"]) for m in all_messages))
