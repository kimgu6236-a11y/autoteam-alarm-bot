from members import format_member, identify_member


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


# 전원 공통 업무는 한 줄로 묶고, 나머지는 담당자별로 모아서 표시
def format_task_sections(tasks, members, mode="test"):
    def key(task):
        return (
            " ".join(task["content"].split()), task.get("deadline"),
            task.get("content_changed"), task.get("deadline_changed")
        )

    order = list(members)
    owners = {}
    for task in tasks:
        member = identify_member(task["owner"], members)
        if member:
            owners.setdefault(key(task), {})[member[0]] = task

    common = {
        k: v for k, v in owners.items()
        if len(members) > 1 and len(v) == len(members)
    }
    sections = []

    if common:
        title = "*공통 할 일*"
        # 실제 채널에서는 팀원만 멘션 (운영진 제외)
        if mode == "live":
            title += " " + " ".join(f"<@{uid}>" for uid in members.values())
        lines = []
        for group in common.values():
            line = format_task(next(iter(group.values())), members, mode)
            if line:
                lines.append("- " + line.split(" : ", 1)[1])
        sections.append(title + "\n" + "\n".join(lines))

    rest = sorted(
        (
            t for t in tasks
            if identify_member(t["owner"], members) and key(t) not in common
        ),
        key=lambda t: order.index(identify_member(t["owner"], members)[0])
    )
    # 한 담당자의 업무는 한 줄에 모아서 표시
    by_owner = {}
    for task in rest:
        line = format_task(task, members, mode)
        if line:
            owner, body = line.split(" : ", 1)
            by_owner.setdefault(owner, []).append(body)

    if by_owner:
        sections.append("*담당자별 할 일*\n\n" + "\n".join(
            owner + " : " + " / ".join(bodies)
            for owner, bodies in by_owner.items()
        ))

    return "\n\n".join(sections)
