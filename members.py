import os
import json
import re


def load_members():
    members = json.loads(os.environ['TEAM_MEMBERS'])
    if not isinstance(members, dict) or not members:
        raise ValueError('TEAM_MEMBERS에 팀원이 없습니다.')
    for name, user_id in members.items():
        if not name.strip():
            raise ValueError('팀원 이름이 비어 있습니다.')
        if not isinstance(user_id, str) or not re.fullmatch(r'[UW][A-Z0-9]+', user_id):
            raise ValueError('잘못된 Slack 사용자 ID입니다.')
    if len(set(members.values())) != len(members):
        raise ValueError('중복된 Slack 사용자 ID입니다.')
    return members


def identify_member(value, members):
    value = value.strip()
    match = re.fullmatch(r'<@([UW][A-Z0-9]+)>', value)
    if match:
        for name, user_id in members.items():
            if match.group(1) == user_id:
                return name, user_id
        return None
    value = value.lstrip('@')
    value = re.sub(r'\s*(님|씨)$', '', value).strip()
    for name, user_id in members.items():
        aliases = {name}
        if re.fullmatch(r'[가-힣]{3}', name):
            aliases.add(name[1:])
        if value in aliases:
            return name, user_id
    return None


def format_member(value, members, mode='test'):
    member = identify_member(value, members)
    if member is None:
        return None
    name, user_id = member
    if mode == 'live':
        return f'<@{user_id}>'
    return name


def create_member_aliases(members):
    aliases = {}
    reverse = {}
    for index, (name, user_id) in enumerate(sorted(members.items()), start=1):
        alias = f'MEMBER_{index:02d}'
        reverse[alias] = name
        keys = [name, user_id, f'<@{user_id}>']
        if re.fullmatch(r'[가-힣]{3}', name):
            keys.append(name[1:])
        for key in keys:
            if key in aliases and aliases[key] != alias:
                raise ValueError('팀원 식별 정보가 중복됩니다.')
            aliases[key] = alias
    return aliases, reverse


def sanitize_text(text, aliases):
    # 연락처와 링크를 먼저 가린 뒤 팀원 식별 정보를 치환합니다.
    text = re.sub(r'[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}', '[이메일]', text)
    text = re.sub(r'01[016789][\s.-]?\d{3,4}[\s.-]?\d{4}', '[전화번호]', text)
    text = re.sub(r'<https?://[^>]+>|https?://[^\s<>]+', '[링크]', text)
    if aliases:
        pattern = '|'.join(re.escape(key) for key in sorted(aliases, key=len, reverse=True))
        text = re.sub(pattern, lambda match: aliases[match.group()], text)
    text = re.sub(r'<@[A-Z0-9]+>', '[사용자]', text)
    return text


def make_private_payload(data, members):
    aliases, reverse = create_member_aliases(members)
    sanitized = {}
    for category, messages in data.items():
        sanitized[category] = []
        for message in messages:
            sanitized[category].append({
                'user': aliases.get(message.get('user'), '[사용자]'),
                'source': message.get('source'),
                'text': sanitize_text(message.get('text', ''), aliases),
                'time': message.get('time')
            })
    payload = {
        'registered_members': list(reverse.keys()),
        'messages': sanitized
    }
    return payload, reverse
