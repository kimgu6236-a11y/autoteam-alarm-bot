
import os
import json
import re


# GitHub Secrets에서 팀원 정보 불러오기
def load_members():
    members = json.loads(os.environ["TEAM_MEMBERS"])

    if not isinstance(members, dict) or len(members) != 4:
        raise ValueError("팀원 4명의 정보를 등록해주세요.")

    for name, user_id in members.items():
        if not name.strip():
            raise ValueError("팀원 이름 설정 오류")

        if not re.fullmatch(r"[UW][A-Z0-9]+", user_id):
            raise ValueError("팀원 ID 형식 오류")

    if len(set(members.values())) != len(members):
        raise ValueError("중복된 팀원 ID가 있습니다.")

    return members


# 팀원 식별
def identify_member(value, members):
    value = value.strip()

    # Slack에서 직접 멘션한 경우
    match = re.fullmatch(r"<@([UW][A-Z0-9]+)>", value)

    if match:
        for name, user_id in members.items():
            if match.group(1) == user_id:
                return name, user_id
        return None

    # 호칭 제거
    value = value.lstrip("@")
    value = re.sub(r"\s*(님|씨)$", "", value)
    value = value.strip()

    # 등록된 팀원의 이름과 비교
    for name, user_id in members.items():
        aliases = {name}

        if re.fullmatch(r"[가-힣]{3}", name):
            aliases.add(name[1:])

        if value in aliases:
            return name, user_id

    # 등록되지 않은 사람 제외
    return None


# 테스트 및 실제 운영의 멘션 구분
def format_member(value, members, mode="test"):
    member = identify_member(value, members)

    if member is None:
        return None

    name, user_id = member

    if mode == "live":
        return f"<@{user_id}>"

    return name
