#!/bin/bash

# Choose your network interface: wlan0 for Wi-Fi, eth0 for Ethernet
IFACE=${1:-wlan0}  # default to wlan0 if not passed as an argument

# Get active connection name for the interface
CONNECTION=$(nmcli -t -f NAME,DEVICE connection show --active | grep "$IFACE" | cut -d: -f1)

if [[ -z "$CONNECTION" ]]; then
    echo "No active connection found for $IFACE."
    exit 1
fi

# Get current DHCP IP, Gateway, DNS, Prefix
IP_INFO=$(nmcli -g IP4.ADDRESS device show "$IFACE" | head -n1)
GATEWAY=$(nmcli -g IP4.GATEWAY device show "$IFACE")
DNS=$(nmcli -g IP4.DNS device show "$IFACE")
PREFIX=$(echo "$IP_INFO" | cut -d'/' -f2)
SUBNET=$(echo "$IP_INFO" | cut -d'.' -f1-3)

# Handle case where DHCP failed and there's no IP
if [[ -z "$IP_INFO" || -z "$SUBNET" ]]; then
    echo "DHCP not available. Using fallback IP."
    SUBNET="192.168.100"
    PREFIX=24
    GATEWAY="$SUBNET.1"
    DNS="1.1.1.1 8.8.8.8"
fi

# Build the desired static IP
STATIC_IP="$SUBNET.150/$PREFIX"

echo "Interface: $IFACE"
echo "Connection: $CONNECTION"
echo "Assigning static IP: $STATIC_IP"
echo "Gateway: $GATEWAY"
echo "DNS: $DNS"

# Apply static IP configuration
nmcli connection modify "$CONNECTION" \
    ipv4.addresses "$STATIC_IP" \
    ipv4.gateway "$GATEWAY" \
    ipv4.dns "$DNS" \
    ipv4.method manual

# Reactivate the connection
nmcli connection down "$CONNECTION"
nmcli connection up "$CONNECTION"

echo "Static IP $STATIC_IP set on $IFACE ($CONNECTION) and will persist after reboot."
