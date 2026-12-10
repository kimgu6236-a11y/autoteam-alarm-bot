name: Slack Bot Control

on:
  workflow_dispatch:
    inputs:
      action:
        description: 'test: 가상 데이터 / preview: 실제 대화를 내 DM으로 / run: 22시 예약 / stop: 중지'
        required: true
        type: choice
        default: test
        options:
          - test
          - preview
          - stop
          - run

  # preview 확인 후에만 활성화 (12:30 UTC = 21:30 KST)
  # schedule:
  #   - cron: '30 12 * * *'

permissions:
  contents: read

concurrency:
  group: slack-bot
  cancel-in-progress: false

jobs:
  bot:
    runs-on: ubuntu-latest
    timeout-minutes: 5

    steps:
      - name: Load repository
        uses: actions/checkout@v6
        with:
          persist-credentials: false

      - name: Check Python syntax
        run: |
          python3 -m py_compile main.py history.py bot_config.py members.py deadlines.py formatter.py analyzer.py

      - name: Run Slack bot
        env:
          SLACK_BOT_TOKEN: ${{ secrets.SLACK_BOT_TOKEN }}
          SLACK_CHANNEL_ID: ${{ secrets.SLACK_CHANNEL_ID }}
          TEST_USER_ID: ${{ secrets.TEST_USER_ID }}
          TEAM_MEMBERS: ${{ secrets.TEAM_MEMBERS }}
          AI_API_KEY: ${{ secrets.AI_API_KEY }}
          GEMINI_MODEL: ${{ vars.GEMINI_MODEL }}
          BOT_ACTIVE: ${{ vars.BOT_ACTIVE }}
          BOT_START_DATE: ${{ vars.BOT_START_DATE }}
          BOT_OPERATING_DAYS: ${{ vars.BOT_OPERATING_DAYS }}
          BOT_MODE: ${{ vars.BOT_MODE }}
          BOT_ACTION: ${{ inputs.action || 'run' }}
        run: python3 main.py
