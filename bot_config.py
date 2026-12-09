
import os
from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))


def get_config():
    active = os.environ["BOT_ACTIVE"].strip().lower()
    start_date = os.environ["BOT_START_DATE"]
    operating_days = int(os.environ["BOT_OPERATING_DAYS"])
    mode = os.environ["BOT_MODE"].strip().lower()

    # 잘못된 설정값 확인
    if active not in ("true", "false"):
        raise ValueError("BOT_ACTIVE 설정 오류")

    if operating_days < 0:
        raise ValueError("BOT_OPERATING_DAYS 설정 오류")

    if mode not in ("test", "live"):
        raise ValueError("BOT_MODE 설정 오류")

    # 한국 시간 기준 운영 시작일
    start = datetime.strptime(
        start_date, "%Y-%m-%d"
    ).replace(tzinfo=KST)

    # 운영 종료일 계산
    end = None

    if operating_days > 0:
        end = start + timedelta(days=operating_days)

    return {
        "active": active == "true",
        "start": start,
        "end": end,
        "mode": mode
    }


def can_run(config):
    now = datetime.now(KST)

    if not config["active"]:
        return False

    if now < config["start"]:
        return False

    if config["end"] is not None:
        if now >= config["end"]:
            return False

    return True


# 설정 확인용 테스트
if __name__ == "__main__":
    config = get_config()

    print("운영 활성화:", config["active"])
    print("운영 시작:", config["start"])
    print("운영 종료:", config["end"])
    print("운영 모드:", config["mode"])
    print("현재 실행 가능:", can_run(config))
