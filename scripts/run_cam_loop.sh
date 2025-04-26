#!/bin/bash
set -euo pipefail
set -x

#─── Function: lookup_ip_for_mac ────────────────────────────────────────────────
# Arguments:
#   $1 = MAC address (any case, with or without surrounding whitespace)
# Returns (echoes):
#   IP address on this LAN if found, or empty string if not found
lookup_ip_for_mac() {
  local raw_mac="$1"
  local mac
  mac=$(echo "$raw_mac" \
          | tr '[:upper:]' '[:lower:]' \
          | xargs)              # lowercase + trim

  # discover outgoing interface & subnet
  local local_ip iface subnet_base
  local_ip=$(ip route get 8.8.8.8 | awk '{print $7; exit}')
  iface=$(ip route get 8.8.8.8 \
           | awk '{
               for (i=1;i<=NF;i++) {
                 if ($i=="dev") { print $(i+1); exit }
               }
             }')
  subnet_base=${local_ip%.*}

  # prime the neighbor table
  for i in {1..254}; do
    ping -c1 -W1 "${subnet_base}.$i" \
      > /dev/null 2>&1 &
  done
  wait

  # now look up our MAC
  ip neigh show dev "$iface" \
    | grep -i "lladdr $mac" \
    | awk '{ print $1; exit }'
}
#───────────────────────────────────────────────────────────────────────────────

#─── Main: expect exactly one argument ─────────────────────────────────────────
if [ $# -ne 1 ]; then
  echo "Usage: $0 <mac-address>"
  exit 1
fi

TARGET_MAC="$1"
CLEAN_MAC="${TARGET_MAC//:/}"
FOUND_IP=$(lookup_ip_for_mac "$TARGET_MAC")

if [ -n "$FOUND_IP" ]; then
  echo "✅ IP address for MAC $TARGET_MAC is $FOUND_IP"

  python3 -m orangepicounter.main_cam --ip "$FOUND_IP" --mac "$CLEAN_MAC"

  exit 0
else
  echo "❌ MAC address $TARGET_MAC not found on the LAN."
  exit 1
fi
#───────────────────────────────────────────────────────────────────────────────
