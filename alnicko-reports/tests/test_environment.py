"""Environment checks for the shared editable skill setup."""

import unittest

import alnicko_reports
import gwscli_wrapper


class EditableEnvironmentTests(unittest.TestCase):
    def test_skill_packages_resolve_to_source_tree(self):
        for module in (gwscli_wrapper, alnicko_reports):
            with self.subTest(module=module.__name__):
                path = module.__file__ or ""
                self.assertNotIn("site-packages", path)
                self.assertNotIn("dist-packages", path)


if __name__ == "__main__":
    unittest.main()
