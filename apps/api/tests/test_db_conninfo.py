import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core import db


class DatabaseConninfoTests(unittest.TestCase):
    def test_space_in_startup_options_is_not_encoded_as_plus(self):
        settings = SimpleNamespace(database_url="postgresql://user:pass@localhost/db?sslmode=require&options=-c%20search_path%3Dqa_schema&pgbouncer=true")
        with patch.object(db, "get_settings", return_value=settings):
            result = db.get_psycopg_conninfo()
        self.assertIn("options=-c%20search_path%3Dqa_schema", result)
        self.assertNotIn("pgbouncer", result)


if __name__ == "__main__":
    unittest.main()
