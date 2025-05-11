#!/bin/bash
ENTRY_POINTS=(
  "orangepicounter/main_api.py"
  "orangepicounter/main_cam.py"
  "orangepicounter/main_monitor.py"
)

for entry in "${ENTRY_POINTS[@]}"; do
  nuitka --standalone --enable-plugin=multiprocessing \
         --include-package=orangepicounter \
         --include-package=orangepicounter.counter \
         --output-dir=dist \
         "$entry"
done