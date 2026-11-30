import os
import tempfile
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

# Loaded before application imports. Tests reset all tables, so isolation is mandatory.
_test_directory = tempfile.TemporaryDirectory(prefix="asha-pytest-")
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_test_directory.name) / 'test.db'}"

# Never spend API quota or use host cloud credentials during regression tests.
for _key in ('OPENAI_API_KEY', 'GOOGLE_TTS_API_KEY', 'GOOGLE_APPLICATION_CREDENTIALS'):
    os.environ[_key] = ''
