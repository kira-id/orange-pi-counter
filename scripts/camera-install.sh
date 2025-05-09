#!/bin/bash

# Available service types to process
declare -a valid_services=("ceklok-main-api" "ceklok-main-monitor" "ceklok-main-cam")

# Check if running as root
if [ "$(id -u)" -ne 0 ]; then
    echo "This script must be run as root. Please use sudo."
    exit 1
fi

# Check for correct arguments
if [ $# -ne 1 ]; then
    echo "Usage: $0 <CAM_ID>"
    echo "Example: $0 ec750ce783e7"
    echo "Example: $0 ec:75:0c:e7:83:e7"
    exit 1
fi

# Copy systemd services
# Function to install and configure a systemd service with custom CAM_ID
install_camera_service() {
    local service_base="$1"
    local cam_id="$2"
    local cam_id_filename=$(echo "$cam_id" | tr -d ':')
    local source_file="/root/orange-pi-counter/scripts/${service_base}.service"
    local target_file="/etc/systemd/system/${service_base}-${cam_id_filename}.service"
    local temp_file="/tmp/${service_base}-${cam_id_filename}.service.tmp"

    echo "Processing service: ${service_base} with CAM_ID: ${cam_id}"
    echo "Service filename will use CAM_ID: ${cam_id_filename}"

    # Check if source file exists
    if [ ! -f "$source_file" ]; then
        echo "Error: Source service file not found at ${source_file}"
        return 1
    fi

    # Create modified service file with new CAM_ID
    sed "s/Environment=\"CAM_ID=.*\"/Environment=\"CAM_ID=${cam_id}\"/" "$source_file" > "$temp_file"

    # Copy the modified service file with sudo
    sudo cp "$temp_file" "$target_file"
    sudo chmod 644 "$target_file"
    rm -f "$temp_file"

    # Reload systemd with sudo
    sudo systemctl daemon-reload

    # Enable and start the service with sudo
    sudo systemctl enable "${service_base}-${cam_id_filename}"
    sudo systemctl start "${service_base}-${cam_id_filename}"

    # Check status
    echo "Service ${service_base}-${cam_id_filename} installed and started. Current status:"
    sudo systemctl status "${service_base}-${cam_id_filename}" --no-pager -l
    echo "--------------------------------------------------"
}

local cam_id="$1"

# Process all services
for service in "${valid_services[@]}"; do
    install_camera_service "$service" "$cam_id"
done

echo "All services installed and started successfully!"
