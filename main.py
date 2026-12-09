
import os
import json
import urllib.request
import urllib.parse
from datetime import datetime, timedelta, timezone

from members import load_members
from deadlines import deadline_info
from formatter import format_tasks, clean_text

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


# 통합 알림 테스트
if __name__ == "__main__":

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
