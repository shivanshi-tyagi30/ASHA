import os
import tempfile
from pathlib import Path

# Loaded before application imports. Tests reset all tables, so isolation is mandatory.
_test_directory = tempfile.TemporaryDirectory(prefix="asha-pytest-")
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_test_directory.name) / 'test.db'}"
