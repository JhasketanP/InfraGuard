#!/usr/bin/env bash
set -u
umask 077
root="$(cd "$(dirname "$0")/.." && pwd)"
mkdir -p "$root/reports" || exit 1
report="$root/reports/health_$(date -u +%Y%m%dT%H%M%SZ).txt"
check() {
  printf '\n## %s\n' "$*"
  if command -v "$1" >/dev/null; then "$@" || echo "Unavailable or insufficient permissions"
  else echo "Missing command $1"; fi
}
{
  check hostname
  check uname -sr
  check cat /etc/os-release
  check uptime
  check free -h
  check df -h /
  check ps -eo pid,comm,%cpu,%mem --sort=-%cpu | head -21
  check ip -brief address
  for service in nginx ssh mysql; do check systemctl is-active "$service"; done
  check journalctl -p err -n 15 --no-pager
} >"$report" 2>&1
echo "$report"
