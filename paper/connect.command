#!/bin/zsh
set -eu
ctl=$(mktemp -d /tmp/huatai.XXXXXX)
trap 'ssh -S "$ctl/socket" -O exit cloudy 2>/dev/null || true; rmdir "$ctl" 2>/dev/null || true' EXIT
ssh -M -S "$ctl/socket" -o ExitOnForwardFailure=yes -o ServerAliveInterval=25 -fNT -L 127.0.0.1:18461:127.0.0.1:18461 cloudy
key=$(ssh -S "$ctl/socket" cloudy 'cat ~/huatai-paper/state/token')
[[ ${#key} -gt 32 ]] || exit 1
site=http://127.0.0.1:18461
if [[ "${1:-}" == render ]]; then site=https://huatai-overnight.onrender.com; fi
open "$site/#paper=$key"
unset key
echo '模拟工作台已打开。保持此窗口运行，按回车断开。'
read -r reply
