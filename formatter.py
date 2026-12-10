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


# 전원 여부와 관계없이 동일한 업무와 마감기한의 담당자를 묶어서 표시
def format_task_sections(tasks, members, mode="test"):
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

        # 변경 여부가 None/False이거나 서로 달라도 같은 업무는 묶습니다.
        key = (content, deadline)
        group = groups.setdefault(key, {
            "owners": set(), "content": content, "deadline": deadline,
            "content_changed": False, "deadline_changed": False
        })
        group["owners"].add(member[0])

        # 한 사람이라도 변경 사항이 있으면 묶인 업무에 변경 표시
        for flag in ("content_changed", "deadline_changed"):
            group[flag] = group[flag] or task.get(flag) is True

    # 같은 담당자 조합의 여러 업무는 기존처럼 한 줄에 모아서 표시
    by_owners = {}
    for group in groups.values():
        owners = tuple(name for name in order if name in group["owners"])
        task = dict(group, owner=owners[0])
        line = format_task(task, members, mode)
        if line:
            by_owners.setdefault(owners, []).append(line.split(" : ", 1)[1])

    lines = []
    for owners, bodies in sorted(by_owners.items(),
                                  key=lambda item: tuple(order.index(n) for n in item[0])):
        names = [format_member(name, members, mode) for name in owners]
        if mode != "live":
            names = [clean_text(name) for name in names]
        lines.append(", ".join(names) + " : " + " / ".join(bodies))

    return "*담당자별 할 일*\n\n" + "\n".join(lines) if lines else ""
