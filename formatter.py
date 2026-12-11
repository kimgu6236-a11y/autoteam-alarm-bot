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
    if task.get("status") in ("completed", "cancelled"):
        return None

    owner = format_member(task.get("owner", ""), members, mode)

    # 등록되지 않은 담당자 제외
    if owner is None:
        return None

    if mode != "live":
        owner = clean_text(owner)

    content = clean_text(task.get("content"))
    if not content:
        return None

    deadline = clean_text(task.get("deadline") or "미정")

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
    return format_task_sections(tasks, members, mode)


# 전원이 맡은 동일 업무만 공통 할 일로 분류하고 나머지는 담당자별로 표시
def format_task_sections(tasks, members, mode="test", only=None):
    order = list(members)
    groups = {}

    for task in tasks:
        if task.get("status") in ("completed", "cancelled"):
            continue

        member = identify_member(task.get("owner", ""), members)
        content = " ".join(str(task.get("content") or "").split())
        deadline = " ".join(str(task.get("deadline") or "미정").split())
        if member is None or not content:
            continue

        # 같은 업무와 마감기한으로 분류하되 변경 표시는 담당자별로 유지
        key = (content, deadline)
        group = groups.setdefault(key, {})
        record = group.setdefault(member[0], {
            "owner": member[0], "content": content, "deadline": deadline,
            "content_changed": False, "deadline_changed": False
        })
        for flag in ("content_changed", "deadline_changed"):
            record[flag] = record[flag] or task.get(flag) is True

    common = []
    by_owner = {name: [] for name in order}

    for group in groups.values():
        # 전원이 아직 맡고 있는 업무만 공통 할 일로 표시
        if len(order) > 1 and set(group) == set(order):
            task = dict(group[order[0]])
            for flag in ("content_changed", "deadline_changed"):
                task[flag] = any(record[flag] for record in group.values())
            line = format_task(task, members, mode)
            if line:
                common.append(line.split(" : ", 1)[1])
            continue

        # 일부 담당자가 겹쳐도 이름을 묶지 않고 각자의 목록에 추가
        for name in order:
            if name not in group:
                continue
            line = format_task(group[name], members, mode)
            if line:
                by_owner[name].append(line.split(" : ", 1)[1])

    # 한 담당자의 여러 업무를 한 줄에 모으되 마감기한은 업무별 표시
    lines = []
    for name in order:
        # only가 있으면 해당 담당자의 업무만 표시 (공통 업무는 유지)
        if not by_owner[name] or (only and name != only):
            continue
        owner = format_member(name, members, mode)
        if mode != "live":
            owner = clean_text(owner)
        lines.append(owner + " : " + " / ".join(by_owner[name]))

    # 내용이 있는 항목만 표시
    sections = []
    if common:
        sections.append("*공통 할 일*\n\n" + "\n".join(common))
    if lines:
        sections.append("*담당자별 할 일*\n\n" + "\n".join(lines))

    return "\n\n".join(sections)
