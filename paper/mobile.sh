#!/bin/bash
set -eu
umask 077
cd "$HOME/huatai-paper"
test -s state/mobile && test -s state/publish || exit 1
cd ~/.config/systemd/user
cat > huatai-mobile.service <<'UNIT'
[Unit]
Description=Publish encrypted paper signals
After=huatai-api.service
Wants=huatai-api.service
[Service]
WorkingDirectory=%h/huatai-paper
ExecStart=%h/huatai-paper/.venv/bin/python -m paper.publish
RuntimeMaxSec=1300
NoNewPrivileges=true
UMask=0077
UNIT
cat > huatai-mobile.timer <<'UNIT'
[Unit]
Description=Shanghai morning paper feed
[Timer]
OnCalendar=Mon..Fri *-*-* 09:31..50:00 Asia/Shanghai
AccuracySec=1s
[Install]
WantedBy=timers.target
UNIT
systemctl --user daemon-reload
systemctl --user enable --now huatai-mobile.timer
systemctl --user list-timers huatai-mobile.timer
