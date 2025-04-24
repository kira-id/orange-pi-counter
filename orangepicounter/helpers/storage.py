import os
import json
import tempfile
import fcntl

from orangepicounter.config import Config

class PersistentStorage:
    """
    A simple persistent storage that saves key-value pairs as JSON files
    under the Config.ROOT_DIRECTORY / "persistent" directory. Provides
    atomic writes and file-based locking to ensure exclusive access.
    """

    def __init__(self, ram=False):
        # Create the base directory for storage
        self.root_dir = os.path.join(
            Config.ROOT_DIRECTORY if not ram else Config.ROOT_TEMP_DIRECTORY,
            "persistent",
        )
        os.makedirs(self.root_dir, exist_ok=True)

    def _get_filepath(self, key):
        # Sanitize key and return the full path to its JSON file
        safe_key = str(key)
        filename = f"{safe_key}.json"
        return os.path.join(self.root_dir, filename)

    def _lock(self, filepath, exclusive=True):
        """
        Acquire a lock for the given filepath. Returns the lock file descriptor.
        exclusive=True acquires an exclusive lock, otherwise a shared lock.
        """
        lock_path = filepath + ".lock"
        # Open (or create) the lock file
        lock_file = open(lock_path, "a+")
        fcntl.flock(
            lock_file,
            fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH
        )
        return lock_file

    def set(self, key, value):
        """
        Store the given value under the given key. Value must be JSON serializable.
        """
        filepath = self._get_filepath(key)
        # Ensure directory exists
        os.makedirs(os.path.dirname(filepath), exist_ok=True)
        # Acquire exclusive lock
        lock_file = self._lock(filepath, exclusive=True)
        try:
            # Write to a temporary file then atomically replace
            dirpath = os.path.dirname(filepath)
            fd, tmp_path = tempfile.mkstemp(dir=dirpath)
            try:
                with os.fdopen(fd, "w") as tmp_file:
                    json.dump(value, tmp_file)
                    tmp_file.flush()
                    os.fsync(tmp_file.fileno())
                os.replace(tmp_path, filepath)
            except Exception:
                # Clean up temp file on error
                os.remove(tmp_path)
                raise
        finally:
            # Release lock
            fcntl.flock(lock_file, fcntl.LOCK_UN)
            lock_file.close()

    def get(self, key, default=None):
        """
        Retrieve the value for the given key. Returns default if not found.
        """
        filepath = self._get_filepath(key)
        # Acquire shared lock
        lock_file = self._lock(filepath, exclusive=False)
        try:
            with open(filepath, "r") as f:
                return json.load(f)
        except FileNotFoundError:
            return default
        finally:
            fcntl.flock(lock_file, fcntl.LOCK_UN)
            lock_file.close()

    def delete(self, key):
        """
        Delete the stored value for the given key.
        """
        filepath = self._get_filepath(key)
        # Acquire exclusive lock
        lock_file = self._lock(filepath, exclusive=True)
        try:
            os.remove(filepath)
        except FileNotFoundError:
            pass
        finally:
            fcntl.flock(lock_file, fcntl.LOCK_UN)
            lock_file.close()

    def keys(self):
        """
        List all stored keys.
        """
        files = os.listdir(self.root_dir)
        return [os.path.splitext(f)[0] for f in files if f.endswith(".json")]
