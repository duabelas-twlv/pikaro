#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if ! python3 -c 'import sys; assert sys.version_info >= (3,12)' 2>/dev/null; then
  echo "Gunakan Python 3.12 atau lebih baru."; exit 1
fi
if [[ ! -x .venv/bin/python ]]; then
  python3 -m venv .venv || { echo 'Di Linux Mint, pasang dulu dengan sudo apt install python3-venv'; exit 1; }
fi
if ! cmp -s requirements.txt .venv/.pikaro; then
  .venv/bin/python -m pip install -r requirements.txt
  cp requirements.txt .venv/.pikaro
fi
if [[ "${1:-}" == "wifi" ]]; then
  ip="${2:-$(ip -4 route get 1.1.1.1 | awk '{for(i=1;i<=NF;i++) if($i=="src"){print $(i+1);exit}}')}"
  .venv/bin/python -c 'import ipaddress,sys; a=ipaddress.IPv4Address(sys.argv[1]);sys.exit(0 if a.is_private and not a.is_loopback else "Masukkan IP lokal Wi-Fi laptop.")' "$ip"
  export BIND="$ip" PUBLIC_URL="http://$ip:${PORT:-8787}"
fi
ulimit -n 4096 2>/dev/null || true
# This helper is only for local testing. Do not use it for production.
if [[ "${PIKARO_PRODUCTION:-0}" == "1" ]]; then
  echo "Gunakan konfigurasi production yang aman, bukan mulai.sh."; exit 1
fi
if [[ -z "${PIKARO_KEY:-}" ]]; then
  export PIKARO_KEY="$(.venv/bin/python -c 'import secrets;print(secrets.token_urlsafe(18))')"
  printf 'Kata sandi pemandu sementara: %s\n' "$PIKARO_KEY"
fi
if [[ -z "${PIKARO_OWNER:-}" ]]; then
  export PIKARO_OWNER="$(.venv/bin/python -c 'import secrets;print(secrets.token_urlsafe(24))')"
  printf 'Kata sandi pemilik sementara: %s\n' "$PIKARO_OWNER"
fi
echo "Jangan bagikan atau proyeksikan terminal ini."
exec .venv/bin/python server.py
