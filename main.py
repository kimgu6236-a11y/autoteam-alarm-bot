
import os
import json
import urllib.request
import urllib.parse
from datetime import datetime, timedelta, timezone

from members import load_members
from deadlines import deadline_info
from formatter import format_tasks, clean_text
from bot_config import get_config, can_run

KST = timezone(timedelta(hours=9))


# Slack API 통신
def slack_api(method, params):
    request = urllib.request.Request(
        "https://slack.com/api/" + method,
        data=urllib.parse.urlencode(params).encode(),
        headers={
            "Authorization": "Bearer " + os.environ["SLACK_BOT_TOKEN"]
        }
    )

    with urllib.request.urlopen(request, timeout=30) as response:
        result = json.loads(response.read())

    if not result.get("ok"):
        raise RuntimeError(method + ": " + result["error"])

    return result



# 기존 예약 메시지 조회
def get_scheduled_messages(channel):
    messages = []
    cursor = ""

    while True:
        params = {"channel": channel, "limit": 100}

        if cursor:
            params["cursor"] = cursor

        result = slack_api(
            "chat.scheduledMessages.list", params
        )

        messages.extend(
            result.get("scheduled_messages", [])
        )

        cursor = result.get(
            "response_metadata", {}
        ).get("next_cursor", "")

        if not cursor:
            return messages


# 알림 예약 및 중복 방지
def schedule_message(channel, message, send_at):
    post_at = int(send_at.timestamp())

    if post_at <= datetime.now(KST).timestamp():
        print("이미 지난 알림 시간입니다.")
        return False

    for item in get_scheduled_messages(channel):
        if (
            int(item["post_at"]) == post_at
            and item.get("text") == message
        ):
            print("동일한 알림이 이미 예약되어 있습니다.")
            return False

    slack_api("chat.scheduleMessage", {
        "channel": channel,
        "text": message,
        "post_at": post_at,
        "link_names": 0
    })

    print("알림 예약 성공:", send_at)
    return True


# 지정된 채널에 남아 있는 봇의 예약 취소
def cancel_scheduled_messages(channel):
    count = 0

    for item in get_scheduled_messages(channel):
        slack_api("chat.deleteScheduledMessage", {
            "channel": channel,
            "scheduled_message_id": item["id"]
        })

        count += 1

    print("취소된 예약 수:", count)


# 통합 알림 메시지 생성
def build_message(analysis, members, mode="test"):
    sections = ["*오늘 하루 요약*"]

    for key, title in [
        ("decisions", "결정 사항"),
        ("discussions", "논의 중인 사항")
    ]:
        lines = []

        for item in analysis.get(key, []):
            prefix = "[변경] " if item.get("changed") else ""
            lines.append("- " + prefix + clean_text(item["content"]))

        if lines:
            sections.append(
                f"*{title}*\n" + "\n".join(lines)
            )

    tasks = []

    for item in analysis.get("tasks", []):
        task = dict(item)

        info = deadline_info(
            task.get("deadline"),
            task["source_time"]
        )

        deadline = info["deadline"]

        if deadline:
            if deadline.hour == 0 and deadline.minute == 0:
                previous_day = deadline - timedelta(days=1)
                task["deadline"] = previous_day.strftime("%m/%d") + " 24:00"
            else:
                task["deadline"] = deadline.strftime("%m/%d %H:%M")
        else:
            task["deadline"] = info["display"]

        tasks.append(task)

    task_message = format_tasks(tasks, members, mode)

    if task_message:
        sections.append(task_message)

    return "\n\n".join(sections)



# 개별 업무 마감 알림 예약
def schedule_task_reminders(tasks, members, config, channel):
    now = datetime.now(KST)

    daily_time = now.replace(
        hour=22, minute=0, second=0, microsecond=0
    )

    next_check = (now + timedelta(days=1)).replace(
        hour=21, minute=30, second=0, microsecond=0
    )

    for item in tasks:
        task = dict(item)

        if task.get("status") in ("completed", "cancelled"):
            continue

        info = deadline_info(
            task.get("deadline"),
            task["source_time"]
        )

        deadline = info["deadline"]
        send_at = info["reminder_at"]

        # 정확한 마감 시간이 없는 업무 제외
        if deadline is None:
            continue

        # 이미 지난 알림 시간 제외
        if send_at <= now:
            continue

        # 오후 10시 통합 알림과 중복 방지
        if send_at == daily_time:
            continue

        # 다음 분석 이후의 알림은 다음 실행에서 처리
        if send_at >= next_check:
            continue

        # 운영 종료 이후 발송 금지
        if config["end"] and send_at >= config["end"]:
            continue

        task["deadline"] = deadline.strftime("%m/%d %H:%M")
        task["content_changed"] = False
        task["deadline_changed"] = False

        body = format_tasks(
            [task], members, config["mode"]
        )

        if not body:
            continue

        message = "*마감 2시간 전 알림*\n\n" + body

        if config["mode"] == "test":
            message = "*[테스트]*\n\n" + message

        schedule_message(channel, message, send_at)



# 운영 기간에 따른 통합 알림 예약
def run_daily(analysis):
    config = get_config()

    if not can_run(config):
        print("봇 운영 기간이 아니거나 중지 상태입니다.")
        return

    now = datetime.now(KST)

    send_at = now.replace(
        hour=22, minute=0, second=0, microsecond=0
    )

    if send_at <= now:
        print("오늘의 알림 시간이 지났습니다.")
        return

    if config["end"] and send_at >= config["end"]:
        print("운영 종료 이후에는 예약하지 않습니다.")
        return

    members = load_members()
    mode = config["mode"]

    # 발송 위치 결정
    if mode == "test":
        dm = slack_api("conversations.open", {
            "users": os.environ["TEST_USER_ID"]
        })
        channel = dm["channel"]["id"]
    else:
        channel = os.environ["SLACK_CHANNEL_ID"]

    # 통합 알림 생성
    message = build_message(
        analysis, members, mode
    )

        # 평일 데일리 미션 알림
    if now.weekday() < 5:
        message = (
            "*데일리 미션*\n"
            "데일리 미션 수행 및 제출 "
            "`(마감기한 : 오늘 24:00)`\n\n"
            + message
        )
    

    # 오후 10시 통합 알림 예약
    if message.strip() != "*오늘 하루 요약*":

        if mode == "test":
            message = "*[테스트]*\n\n" + message

        schedule_message(channel, message, send_at)

    else:
        print("새로운 내용이나 변경 사항이 없습니다.")

    # 개별 업무 마감 알림 예약
    schedule_task_reminders(
        analysis.get("pending_tasks", analysis.get("tasks", [])),
        members,
        config,
        channel
    )


# 통합 알림 테스트
if __name__ == "__main__":
    # 봇 운영 중지 및 예약 취소
    if os.getenv("BOT_ACTION") == "stop":
        if os.getenv("BOT_ACTIVE") != "false":
            raise RuntimeError("BOT_ACTIVE를 false로 변경해주세요.")

        # 팀 채널 예약 취소
        cancel_scheduled_messages(
            os.environ["SLACK_CHANNEL_ID"]
        )

        # 테스트 DM 예약 취소
        dm = slack_api("conversations.open", {
            "users": os.environ["TEST_USER_ID"]
        })

        cancel_scheduled_messages(dm["channel"]["id"])

        print("봇 운영 중지 및 예약 취소 완료")
        raise SystemExit(0)
    if os.getenv("BOT_MODE") != "test":
        raise RuntimeError("테스트 모드에서만 실행할 수 있습니다.")

    members = load_members()
    now = datetime.now(KST).isoformat()
    names = list(members.keys())

    # 가상의 분석 결과
    analysis = {
        "decisions": [
            {"content": "팀 업무 관리에 노션 활용"}
        ],
        "discussions": [
            {"content": "자동화 업무 우선순위 선정"}
        ],
        "tasks": [
            {
                "owner": names[0],
                "content": "기업 분석 자료 작성",
                "deadline": "내일 오후 6시",
                "source_time": now
            },
            {
                "owner": names[1],
                "content": "기업 분석 및 경쟁사 조사",
                "deadline": "오늘까지",
                "source_time": now,
                "content_changed": True
            },
            {
                "owner": names[2],
                "content": "자동화 사례 조사",
                "deadline": "내일까지",
                "source_time": now,
                "deadline_changed": True
            },
            {
                "owner": names[3],
                "content": "노션 템플릿 제작",
                "deadline": "최대한 빨리",
                "source_time": now
            }
        ]
    }

    message = "*[테스트 - 가상의 업무]*\n\n"
    message += build_message(analysis, members, "test")

    dm = slack_api("conversations.open", {
        "users": os.environ["TEST_USER_ID"]
    })

    slack_api("chat.postMessage", {
        "channel": dm["channel"]["id"],
        "text": message,
        "link_names": 0
    })

    print("통합 알림 테스트 발송 성공")
