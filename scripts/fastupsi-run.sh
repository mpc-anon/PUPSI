#!/usr/bin/env bash
set -euo pipefail
cd /home/fastupsi/build
prot=$1
workload=$2
network=$3
flags=()
peer=()
if [[ $workload == deletion ]]; then flags+=(-del); peer+=(-del); fi
case "$network" in
  LAN) flags+=(-LAN);;
  WAN200) flags+=(-WAN 200);;
  WAN50) flags+=(-WAN 50);;
  WAN5) flags+=(-WAN 5);;
  *) exit 2;;
esac
timeout 300 ./frontend/main -party 0 -prot "$prot" -days 8 "${flags[@]}" >/tmp/pupsi-baseline-p0.log 2>&1 & p0=$!
timeout 300 ./frontend/main -party 1 -prot "$prot" -days 8 "${peer[@]}" >/tmp/pupsi-baseline-p1.log 2>&1 & p1=$!
set +e
wait "$p0"; r0=$?
wait "$p1"; r1=$?
set -e
printf 'party0=%s party1=%s\n' "$r0" "$r1"
[[ $r0 == 0 && $r1 == 0 ]]
