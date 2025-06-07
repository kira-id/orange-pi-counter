#!/bin/bash

# conda install libpython-static
# pip install nuitka

ENTRY_POINTS=(
  "orangepicounter/main_api.py"
  "orangepicounter/main_cam.py"
  "orangepicounter/main_monitor.py"
)

for entry in "${ENTRY_POINTS[@]}"; do
  nuitka --standalone --enable-plugin=multiprocessing,no-qt \
         --static-libpython=yes \
         --show-memory \
         --include-package=orangepicounter \
         --include-package=orangepicounter.counter \
         --include-package=orangepicounter.database \
         --include-package=orangepicounter.helpers \
         --include-data-dir=orangepicounter=orangepicounter \
         --output-dir=dist \
         "$entry"
done