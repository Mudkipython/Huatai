#!/bin/bash
set -eu
umask 077
cd "$HOME/huatai-paper"
mkdir -p state ~/.config/systemd/user
test -s state/token || .venv/bin/python -c 'import secrets;print(secrets.token_urlsafe(32))' >state/token
cd ~/.config/systemd/user
cat >huatai-api.service <<'UNIT'
[Unit]
Description=Huatai private paper API
[Service]
WorkingDirectory=%h/huatai-paper
ExecStart=%h/huatai-paper/.venv/bin/uvicorn paper.api:app --host 127.0.0.1 --port 18461 --no-access-log
Restart=on-failure
UMask=0077
NoNewPrivileges=true
[Install]
WantedBy=default.target
UNIT
cat >huatai-scan.service <<'UNIT'
[Unit]
Description=Huatai first closed 15 minute candle
[Service]
Type=oneshot
WorkingDirectory=%h/huatai-paper
ExecStart=%h/huatai-paper/.venv/bin/python -m paper.scan
TimeoutStartSec=200
UMask=0077
NoNewPrivileges=true
UNIT
cat >huatai-scan.timer <<'UNIT'
[Unit]
Description=Huatai Shanghai weekday paper signal
[Timer]
OnCalendar=Mon..Fri *-*-* 09:45:25 Asia/Shanghai
AccuracySec=1s
Persistent=false
[Install]
WantedBy=timers.target
UNIT
systemctl --user daemon-reload
systemctl --user enable --now huatai-api.service huatai-scan.timer
systemctl --user restart huatai-api.service huatai-scan.timer
systemctl --user list-timers huatai-scan.timer --no-pager
