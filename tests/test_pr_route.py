"""Promotion routing must reject a foreign QA branch and direct feature releases."""
import unittest
from scripts.check_pr_route import validate


def event(base="QA", head="feature/example", source="rakin73/atlas_control"):
    return {"pull_request": {"base": {"ref": base, "repo": {"full_name": "rakin73/atlas_control"}},
                            "head": {"ref": head, "repo": {"full_name": source}}}}


class BranchRouteTests(unittest.TestCase):
    def test_feature_enters_qa_and_qa_promotes(self):
        self.assertEqual(validate(event()), "QA")
        self.assertEqual(validate(event("Prod", "QA")), "Prod")

    def test_prod_rejects_feature_or_foreign_qa_or_missing_repository(self):
        for head, source in (("feature/example", "rakin73/atlas_control"), ("QA", "someone/atlas_control"),
                             ("qa", "rakin73/atlas_control")):
            with self.subTest(head=head, source=source), self.assertRaises(ValueError):
                validate(event("Prod", head, source))
        data = event("Prod", "QA")
        data["pull_request"]["head"]["repo"] = None
        with self.assertRaises(ValueError):
            validate(data)

    def test_master_and_unknown_targets_rejected(self):
        for target in ("master", "main", "prod"):
            with self.subTest(target=target), self.assertRaises(ValueError):
                validate(event(target))


if __name__ == "__main__":
    unittest.main()
