import os
import json
import urllib.request
import urllib.parse
from datetime import datetime, timedelta, timezone

from members import (
    load_members, identify_member, make_private_payload
)
from deadlines import deadline_info
from formatter import format_tasks, clean_text
from bot_config import get_config, can_run

KST = timezone(timedelta(hours=9))


# Slack API 통신

def slack_api(method, params):
    request = urllib.request.Request(
        'https://slack.com/api/' + method,
        data=urllib.parse.urlencode(params).encode(),
        headers={'Authorization': 'Bearer ' + os.environ['SLACK_BOT_TOKEN']}
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        result = json.loads(response.read())
    if not result.get('ok'):
        raise RuntimeError(method + ': ' + result.get('error', 'unknown_error'))
    return result


def get_test_channel():
    return slack_api('conversations.open', {
        'users': os.environ['TEST_USER_ID']
    })['channel']['id']


def get_scheduled_messages(channel):
    messages = []
    cursor = ''
    while True:
        params = {'channel': channel, 'limit': 100}
        if cursor:
            params['cursor'] = cursor
        result = slack_api('chat.scheduledMessages.list', params)
        messages.extend(result.get('scheduled_messages', []))
        cursor = result.get('response_metadata', {}).get('next_cursor', '')
        if not cursor:
            return messages


def schedule_message(channel, message, send_at):
    post_at = int(send_at.timestamp())
    if post_at <= datetime.now(KST).timestamp():
        print('이미 지난 알림 시간입니다.')
        return False
    for item in get_scheduled_messages(channel):
        if int(item['post_at']) == post_at and item.get('text') == message:
            print('동일한 알림이 이미 예약되어 있습니다.')
            return False
    slack_api('chat.scheduleMessage', {
        'channel': channel, 'text': message,
        'post_at': post_at, 'link_names': 0
    })
    print('알림 예약 성공:', send_at)
    return True


def cancel_scheduled_messages(channel):
    count = skipped = 0
    for item in get_scheduled_messages(channel):
        if int(item['post_at']) - datetime.now(KST).timestamp() <= 60:
            skipped += 1
            continue
        slack_api('chat.deleteScheduledMessage', {
            'channel': channel, 'scheduled_message_id': item['id']
        })
        count += 1
    print('취소된 예약 수:', count)
    print('취소하지 못한 예약 수:', skipped)


def sync_scheduled_messages(channel, planned):
    desired = {(int(at.timestamp()), text) for at, text in planned}
    kept = set()
    outdated = []
    for item in get_scheduled_messages(channel):
        text = item.get('text', '')
        body = text.removeprefix('*[테스트]*\n\n')
        if not body.startswith(('*데일리 미션*', '*오늘 하루 요약*', '*마감 2시간 전 알림*')):
            continue
        key = (int(item['post_at']), text)
        if key in desired and key not in kept:
            kept.add(key)
        else:
            outdated.append(item)
