
import re
from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))
WEEKDAYS = "월화수목금토일"


# 마감 날짜 및 시간 계산
def parse_deadline(raw, source_time):
    if not isinstance(raw, str):
        return None

    if isinstance(source_time, str):
        source_time = datetime.fromisoformat(source_time)

    if source_time.tzinfo is None:
        raise ValueError("원본 메시지의 시간대가 필요합니다.")

    base = source_time.astimezone(KST).date()
    text = re.sub(r"\s*까지$", "", raw.strip()).strip()

    date_pattern = (
        r"(?:(?:\d{4}[-/.])?\d{1,2}[-/.]\d{1,2}"
        r"|(?:\d{4}년\s*)?\d{1,2}월\s*\d{1,2}일"
        r"|오늘|당일|내일|모레"
        r"|(?:(?:이번|다음)\s*주\s*)?[월화수목금토일]요일)"
    )

    # 날짜만 명시된 경우 해당 날짜 자정으로 처리
    if re.fullmatch(date_pattern, text):
        text += " 자정"

    match = re.fullmatch(
        rf"({date_pattern})\s+(.+)", text
    )

    if not match:
        return None

    date_text, time_text = match.groups()

    try:
        # 상대적인 날짜 계산
        if date_text in ("오늘", "당일", "내일", "모레"):
            offset = {
                "오늘": 0,
                "당일": 0,
                "내일": 1,
                "모레": 2
            }
            day = base + timedelta(days=offset[date_text])

        # 요일 계산
        elif date_text.endswith("요일"):
            target = WEEKDAYS.index(date_text[-3])

            if date_text.startswith("이번"):
                delta = target - base.weekday()
            elif date_text.startswith("다음"):
                delta = 7 + target - base.weekday()
            else:
                delta = (target - base.weekday()) % 7

            day = base + timedelta(days=delta)

        # 날짜가 직접 명시된 경우
        else:
            nums = list(map(
                int, re.findall(r"\d+", date_text)
            ))

            if len(nums) == 2:
                nums.insert(0, base.year)

            day = datetime(*nums).date()

        # 자정 및 정오 처리
        if time_text in (
            "자정", "밤 12시", "밤 12시 정각"
        ):
            hour, minute = 24, 0

        elif time_text == "정오":
            hour, minute = 12, 0

        else:
            clock = re.fullmatch(
                r"(?:(오전|오후|저녁|밤)\s*)?"
                r"(\d{1,2})(?::(\d{2})|시(?:\s*(\d{1,2})분)?)",
                time_text
            )

            if not clock:
                return None

            period, h, colon_m, korean_m = clock.groups()

            hour = int(h)
            minute = int(colon_m or korean_m or 0)

            if period:
                if not 1 <= hour <= 12:
                    return None

                if period in ("저녁", "밤") and hour == 12:
                    if period == "밤" and minute == 0:
                        hour = 24
                    else:
                        return None

                elif period == "오전":
                    hour %= 12

                else:
                    hour = hour % 12 + 12

            elif colon_m is None and 1 <= hour <= 12:
                return None

        if not 0 <= minute < 60:
            return None

        if hour == 24 and minute == 0:
            day += timedelta(days=1)
            hour = 0

        if not 0 <= hour < 24:
            return None

        return datetime.combine(
            day, datetime.min.time(), KST
        ).replace(hour=hour, minute=minute)

    except ValueError:
        return None


# 마감 2시간 전 계산
def reminder_time(deadline):
    if deadline is None:
        return None

    return deadline - timedelta(hours=2)


# 알림에 표시할 마감 정보 생성
def deadline_info(raw, source_time):
    raw = (raw or "").strip()
    deadline = parse_deadline(raw, source_time)

    return {
        "original": raw,
        "deadline": deadline,
        "display": (
            deadline.strftime("%Y-%m-%d %H:%M")
            if deadline else raw or "미정"
        ),
        "reminder_at": reminder_time(deadline)
    }
