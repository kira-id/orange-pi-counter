#!/bin/bash

# Configuration
SCRIPT_NAME="counter.py"  # Replace with your Python script name
LOG_FILE="script_restart.log"
MAX_RESTARTS=100
SLEEP_BETWEEN_RESTARTS=5

# Initialize restart counter
RESTART_COUNT=0

# Function to log messages
log() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $1" >> "$LOG_FILE"
}

# Main loop
while [ $RESTART_COUNT -lt $MAX_RESTARTS ]; do
    log "Starting $SCRIPT_NAME (Attempt $((RESTART_COUNT+1))/$MAX_RESTARTS)"
    
    # Run the Python script and capture its exit code
    python3 "$SCRIPT_NAME"
    EXIT_CODE=$?
    
    # Log the exit status
    if [ $EXIT_CODE -eq 0 ]; then
        log "Script exited normally - stopping"
        break
    else
        log "Script crashed with exit code $EXIT_CODE - restarting in $SLEEP_BETWEEN_RESTARTS seconds"
        ((RESTART_COUNT++))
        sleep $SLEEP_BETWEEN_RESTARTS
    fi
done

if [ $RESTART_COUNT -ge $MAX_RESTARTS ]; then
    log "Maximum restart attempts reached - giving up"
fi
