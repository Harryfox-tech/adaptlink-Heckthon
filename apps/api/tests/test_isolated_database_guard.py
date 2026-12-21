import unittest

from isolated_database import require_isolated_conninfo


class IsolatedDatabaseGuardTest(unittest.TestCase):
    def test_only_explicit_dedicated_local_connection_is_accepted(self):
        value = "postgresql://adaptation_test@127.0.0.1:55439/postgres"
        self.assertEqual(require_isolated_conninfo(value), value)
        for value in (None, "postgresql://adaptation_test@example.invalid/db", "postgresql://business@localhost/db", "host=localhost hostaddr=192.0.2.1 user=adaptation_test dbname=test"):
            with self.assertRaises(RuntimeError):
                require_isolated_conninfo(value)
