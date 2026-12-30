#!/bin/bash
set -eu
cd ~/.config/systemd/user
cat >huatai-wake.service <<'UNIT'
[Service]
WorkingDirectory=%h/huatai-paper
ExecStart=%h/huatai-paper/.venv/bin/python -m paper.wake
Restart=on-failure
NoNewPrivileges=true
[Install]
WantedBy=default.target
UNIT
mkdir -p huatai-practice.service.d
cat >huatai-practice.service.d/refresh.conf <<'UNIT'
[Unit]
After=huatai-universe.service
[Service]
ExecStartPre=%h/huatai-paper/.venv/bin/python -m paper.universe --ensure
TimeoutStartSec=300
UNIT
systemctl --user daemon-reload
systemctl --user enable --now huatai-wake.service
