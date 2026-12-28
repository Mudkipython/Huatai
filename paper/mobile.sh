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
RuntimeMaxSec=7500
NoNewPrivileges=true
UMask=0077
UNIT
cat > huatai-mobile.timer <<'UNIT'
[Unit]
Description=Shanghai morning paper feed
[Timer]
OnCalendar=Mon..Fri *-*-* 09:31..59:00 Asia/Shanghai
OnCalendar=Mon..Fri *-*-* 10,13:*:00 Asia/Shanghai
OnCalendar=Mon..Fri *-*-* 11:00..29:00 Asia/Shanghai
OnCalendar=Mon..Fri *-*-* 14:00..54:00 Asia/Shanghai
AccuracySec=1s
[Install]
WantedBy=timers.target
UNIT
cat > huatai-practice.service <<'UNIT'
[Service]
Type=oneshot
WorkingDirectory=%h/huatai-paper
ExecStart=%h/huatai-paper/.venv/bin/python -m paper.practice
TimeoutStartSec=120
UMask=0077
UNIT
cat > huatai-practice.timer <<'UNIT'
[Timer]
OnCalendar=Mon..Fri *-*-* 09:30..59:00 Asia/Shanghai
OnCalendar=Mon..Fri *-*-* 10,13,14:*:00 Asia/Shanghai
OnCalendar=Mon..Fri *-*-* 11:00..33:00 Asia/Shanghai
OnCalendar=Mon..Fri *-*-* 15:00,03,06:00 Asia/Shanghai
AccuracySec=1s
[Install]
WantedBy=timers.target
UNIT
cat > huatai-universe.service <<'UNIT'
[Service]
Type=oneshot
WorkingDirectory=%h/huatai-paper
ExecStart=%h/huatai-paper/.venv/bin/python -m paper.universe
TimeoutStartSec=240
UMask=0077
UNIT
cat > huatai-universe.timer <<'UNIT'
[Timer]
OnCalendar=Mon..Fri *-*-* 09:05,21:00 Asia/Shanghai
OnCalendar=Mon..Fri *-*-* 10,11,13,14:05:00 Asia/Shanghai
Persistent=true
[Install]
WantedBy=timers.target
UNIT
systemctl --user daemon-reload
systemctl --user enable --now huatai-universe.timer
systemctl --user enable --now huatai-practice.timer
systemctl --user enable --now huatai-mobile.timer
systemctl --user restart huatai-mobile.timer huatai-practice.timer
systemctl --user list-timers huatai-mobile.timer huatai-practice.timer
