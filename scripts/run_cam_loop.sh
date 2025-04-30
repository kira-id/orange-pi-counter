#!/bin/bash
set -x  # Keep tracing for debugging, remove if not needed

#─── Configuration ──────────────────────────────────────────────────────────────
CACHE_DIR="/usr/local/cekloksmk/caches"
mkdir -p "$CACHE_DIR"  # Create directory if not exists
TARGET_MAC="$1"
TARGET_MAC="${TARGET_MAC^^}"
CLEAN_MAC="${TARGET_MAC//:/}"
CACHE_FILE="${CACHE_DIR}/.mac_ip_cache_${CLEAN_MAC}.txt"  # MAC-specific cache

#─── Cache Management ──────────────────────────────────────────────────────────
read_cache() {
  [[ -f "$CACHE_FILE" ]] || return 1
  
  local cached_mac cached_ip timestamp now
  now=$(date +%s)
  
  # Read cache with file lock
  {
    flock -s 3
    IFS=, read -r cached_mac cached_ip timestamp < "$CACHE_FILE"
    [[ "$cached_mac" == "$CLEAN_MAC" ]] || return 2
    echo "$cached_ip"
  } 3<"$CACHE_FILE"
}

write_cache() {
  local ip="$1"
  {
    flock -x 3
    echo "${CLEAN_MAC},${ip},$(date +%s)" > "$CACHE_FILE"
  } 3>"$CACHE_FILE"
}

#─── Robust MAC Lookup ─────────────────────────────────────────────────────────
lookup_ip_for_mac() {
  {
    # MAC normalization with validation
    local mac=$(echo "$1" | tr -d '[:]' | tr '[:upper:]' '[:lower:]')
    [[ "${#mac}" -eq 12 ]] || { echo "Invalid MAC length" >&2; return 1; }
    
    # Network discovery with validation
    local network_info=$(ip route get 8.8.8.8 2>/dev/null | awk '{print $3,$5,$7}')
    [[ -n "$network_info" ]] || { echo "No network route" >&2; return 2; }
    
    local _ iface local_ip
    read -r _ iface local_ip <<< "$network_info"
    [[ -n "$iface" && -n "$local_ip" ]] || { echo "Invalid network info" >&2; return 3; }

    # Subnet detection (works for /24 and larger subnets)
    local subnet_base=$(ip -4 addr show dev "$iface" | 
                       awk '/inet / {split($2,a,/\./); print a[1]"."a[2]"."a[3]}')

    # ARP scanning with retries
    local found_ip
    for _ in {1..3}; do
      # Limited parallel pings
      seq 1 254 | xargs -P 30 -I {} bash -c \
        "ping -c1 -W1 ${subnet_base}.{} >/dev/null 2>&1 || true"
      
      # Check ARP with status filter
      found_ip=$(ip neigh show dev "$iface" 2>/dev/null |
                 grep -i "lladdr ${mac:0:2}:${mac:2:2}:${mac:4:2}:${mac:6:2}:${mac:8:2}:${mac:10:2}" |
                 awk '$NF == "REACHABLE" {print $1; exit}')
      
      [[ -n "$found_ip" ]] && break
      sleep 2
    done

    [[ -n "$found_ip" ]] && echo "$found_ip"
  } 2>/dev/null  # Suppress all errors from this block
}

#─── Main Execution ────────────────────────────────────────────────────────────
# Try fresh lookup first
FOUND_IP=$(lookup_ip_for_mac "$TARGET_MAC" || true)

# Fallback 1: Use cache if fresh lookup failed
if [[ -z "$FOUND_IP" ]]; then
  FOUND_IP=$(read_cache || true)
  [[ -n "$FOUND_IP" ]] && CACHE_SOURCE=" (cached)"
fi

# Fallback 2: Try cached IP validation
if [[ -z "$FOUND_IP" ]]; then
  LAST_IP=$(read_cache 2>/dev/null || true)
  if [[ -n "$LAST_IP" ]]; then
    # Verify with 3 ping attempts
    for _ in {1..3}; do
      if ping -c1 -W2 "$LAST_IP" &>/dev/null; then
        FOUND_IP="$LAST_IP"
        CACHE_SOURCE=" (stale but responsive)"
        break
      fi
      sleep 1
    done
  fi
fi

# Final decision
if [[ -n "$FOUND_IP" ]]; then
  echo "✅ IP address for MAC $TARGET_MAC${CACHE_SOURCE:-}: $FOUND_IP"
  [[ -z "$CACHE_SOURCE" ]] && write_cache "$FOUND_IP"
  python3 -m orangepicounter.main_cam --ip "$FOUND_IP" --mac "$CLEAN_MAC"
  exit 0
else
  echo "❌ MAC address $TARGET_MAC not found, cache invalid"
  exit 1
fi
