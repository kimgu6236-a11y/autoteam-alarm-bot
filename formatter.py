
from members import format_member


# Slack 특수문자 및 의도하지 않은 멘션 방지
def clean_text(value):
    text = " ".join(str(value or "").split())

    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace("`", "'")
    )


# 담당자별 업무 알림 형식
def format_task(task, members, mode="test"):
    owner = format_member(
        task["owner"], members, mode
    )

    # 등록되지 않은 담당자 제외
    if owner is None:
        return None

    if mode != "live":
        owner = clean_text(owner)

    content = clean_text(task.get("content"))

    if not content:
        return None

    deadline = clean_text(
        task.get("deadline") or "미정"
    )

    # 업무 내용 변경 표시
    if task.get("content_changed") is True:
        content = "[변경] " + content

    # 마감기한 변경 표시
    deadline_label = "마감기한"

    if task.get("deadline_changed") is True:
        deadline_label += "[변경]"

    return (
        f"{owner} : {content} "
        f"`({deadline_label} : {deadline})`"
    )


# 여러 업무를 하나의 메시지로 구성
def format_tasks(tasks, members, mode="test"):
    lines = []

    for task in tasks:
        line = format_task(task, members, mode)

        if line:
            lines.append(line)

    if not lines:
        return ""

    return "*담당자별 할 일*\n\n" + "\n".join(lines)
