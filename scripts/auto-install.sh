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

# Install the conda
wget -O Miniforge3.sh "https://github.com/conda-forge/miniforge/releases/latest/download/Miniforge3-$(uname)-$(uname -m).sh"
bash Miniforge3.sh -b
/root/miniforge3/bin/conda config --set auto_activate_base true
/root/miniforge3/bin/conda init
source ~/.bashrc
rm -f Miniforge3.sh

# install the necessaaryry packages
sudo apt update
sudo apt install -y \
    python3-pip \
    mysql-server \
    python-is-python3 \
    ffmpeg libsm6 libxext6 \
    net-tools \
    watchdog

# Apply watchdog
sudo systemctl enable watchdog
sudo systemctl start watchdog

# Automate MySQL secure installation and database setup

# Run mysql_secure_installation with default options
echo "Running mysql_secure_installation..."
sudo mysql_secure_installation --use-default

# Start and enable MySQL service
echo "Starting MySQL service..."
sudo systemctl start mysql
sudo systemctl enable mysql

# Check MySQL service status
echo "Checking MySQL status..."
sudo systemctl status mysql

# MySQL commands to configure password policy and create database/user
echo "Configuring MySQL and creating database/user..."
sudo mysql -u root <<EOF
SET GLOBAL validate_password.policy=LOW;
CREATE DATABASE IF NOT EXISTS matawalet;
CREATE USER IF NOT EXISTS 'samuelkk'@'localhost' IDENTIFIED BY 'samuelkk_2025';
GRANT ALL PRIVILEGES ON matawalet.* TO 'samuelkk'@'localhost';
FLUSH PRIVILEGES;
EOF

echo "MySQL setup completed successfully!"

# Makedir local storage
sudo mkdir -p /usr/local/cekloksmk
sudo mkdir -p /usr/local/cekloksmk/logs
sudo chmod 777 -R /usr/local/cekloksmk

# Synchronize the time
sudo date -s "$(wget --method=HEAD -qSO- --max-redirect=0 google.com 2>&1 | sed -n 's/^ *Date: *//p')"

# Clone the repository
git clone https://samkoesnadi:REDACTED_SECRET_4@github.com/ceklok-smk/orange-pi-counter

pip3 install -e orange-pi-counter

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

# Check if the cron job already exists
if sudo crontab -l | grep -q "shutdown -r now"; then
    echo "Reboot cron job already exists."
fi

# Add the cron job
(sudo crontab -l 2>/dev/null; echo "0 0 * * * /sbin/shutdown -r now") | sudo crontab -

# Verify the cron job was added
if sudo crontab -l | grep -q "shutdown -r now"; then
    echo "Successfully added daily reboot cron job."
else
    echo "Failed to add cron job."
fi
