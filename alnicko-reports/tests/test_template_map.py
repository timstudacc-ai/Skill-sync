"""Offline tests for the bundled exact-name template map."""

import unittest

from alnicko_reports import AlnickoReportError, TemplateMap
from alnicko_reports.template_map import _parse_entries


class TemplateMapTests(unittest.TestCase):
    def test_default_loads_bundled_map(self):
        template_map = TemplateMap.default()
        names = template_map.names()
        self.assertEqual(len(names), 78)
        self.assertEqual(names, tuple(sorted(names)))
        self.assertEqual(
            template_map.resolve("AL: Report_(Vert)"),
            "1H5vszdNNunGChWisOtafbJxkkW6b4MfSahfUYidg_KI",
        )
        self.assertEqual(
            template_map.resolve("CD: Report_(Vert) "),
            "1VSVW80t67nVlewMvB2Wr0O5oyDMI1U9PGJTPxzRVc8w",
        )
        self.assertEqual(
            TemplateMap().resolve("AL: Report_(Vert)"),
            "1H5vszdNNunGChWisOtafbJxkkW6b4MfSahfUYidg_KI",
        )

    def test_custom_mapping_and_unknown_name(self):
        template_map = TemplateMap({"Exact Name": "file-id"})
        self.assertEqual(template_map.names(), ("Exact Name",))
        self.assertEqual(template_map.resolve("Exact Name"), "file-id")
        for bad in ("exact name", "Exact Name ", "", " ", None):
            with self.subTest(name=bad):
                with self.assertRaises(AlnickoReportError):
                    template_map.resolve(bad)

    def test_mapping_validation(self):
        valid_entries = [
            "not a mapping",
            {},
            {"": "id"},
            {"   ": "id"},
            {"name": ""},
            {"name": "   "},
            {"name": 123},
            {123: "id"},
        ]
        for entries in valid_entries:
            with self.subTest(entries=entries):
                with self.assertRaises(AlnickoReportError):
                    TemplateMap(entries)

    def test_duplicate_json_keys_are_rejected(self):
        with self.assertRaisesRegex(AlnickoReportError, "duplicate"):
            _parse_entries('{"A": "1", "A": "2"}')

    def test_invalid_json_and_non_object_are_rejected(self):
        for text in ("{", "[]", '"text"', "null"):
            with self.subTest(text=text):
                with self.assertRaises(AlnickoReportError):
                    _parse_entries(text)


if __name__ == "__main__":
    unittest.main()
