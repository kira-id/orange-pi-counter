from pathlib import Path

ROOT_DIRECTORY = "/usr/local/cekloksmk"

def get_root_directory():
    Path(ROOT_DIRECTORY).mkdir(parents=True, exist_ok=True)
    return ROOT_DIRECTORY
