import unittest

from config import _normalize_database_url


class DatabaseUrlNormalizationTests(unittest.TestCase):
    def test_postgresql_url_uses_installed_psycopg2_driver(self):
        url = "postgresql://user:password@db.example.com/app"

        self.assertEqual(
            _normalize_database_url(url),
            "postgresql+psycopg2://user:password@db.example.com/app",
        )

    def test_legacy_postgres_url_uses_installed_psycopg2_driver(self):
        url = "postgres://user:password@db.example.com/app"

        self.assertEqual(
            _normalize_database_url(url),
            "postgresql+psycopg2://user:password@db.example.com/app",
        )

    def test_other_database_urls_are_unchanged(self):
        for url in (
            "sqlite:///local.db",
            "postgresql+psycopg://user:password@db.example.com/app",
        ):
            with self.subTest(url=url):
                self.assertEqual(_normalize_database_url(url), url)


if __name__ == "__main__":
    unittest.main()
