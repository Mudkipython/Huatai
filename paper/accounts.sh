#!/bin/bash
set -eu
umask 077
cd ~/huatai-paper
.venv/bin/python -m paper.accounts --init
cd ~/.config/systemd/user
cat > huatai-accounts.service <<'UNIT'
[Unit]
Description=Huatai isolated paper accounts
[Service]
Type=oneshot
WorkingDirectory=%h/huatai-paper
ExecStart=%h/huatai-paper/.venv/bin/python -m paper.accounts
Environment=OMP_NUM_THREADS=1
TimeoutStartSec=55
NoNewPrivileges=true
UMask=0077
UNIT
cat > huatai-accounts.timer <<'UNIT'
[Timer]
OnCalendar=Mon..Fri *-*-* 09:35,36:25 Asia/Shanghai
OnCalendar=Mon..Fri *-*-* 10:00,05:25 Asia/Shanghai
OnCalendar=Mon..Fri *-*-* 14:30,35:25 Asia/Shanghai
OnCalendar=Mon..Fri *-*-* 15:05:15 Asia/Shanghai
AccuracySec=1s
Persistent=false
[Install]
WantedBy=timers.target
UNIT
systemctl --user daemon-reload
systemctl --user enable --now huatai-accounts.timer
systemctl --user list-timers huatai-accounts.timer
