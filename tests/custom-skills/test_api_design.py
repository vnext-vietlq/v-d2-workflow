"""Black-box API design checks, no project or network required."""
import json
import re
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SKILL = Path(__file__).resolve().parents[2] / "skills/api-design"


class ApiDesign(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.docs = self.root / "docs"
        self.tag = self.docs / "pets"
        self.tag.mkdir(parents=True)
        self.file = self.tag / "get-pet.md"
        self.body = "# `GET /pets/{id}` — Read\n| operationId | `getPet` |\n| Tag | pets |\n"
        self.body += "".join(f"## {n}. Topic\nEvidence\n" for n in range(1, 13))
        self.file.write_text(self.body, encoding="utf8")

    def check(self, contract=None, fail=False):
        cmd = [sys.executable, "-B", SKILL / "scripts/validate_api.py", self.docs]
        if contract is not None:
            path = self.root / "openapi"
            path.write_text(contract, encoding="utf8")
            cmd.extend(["--contract", path])
        run = subprocess.run(cmd, capture_output=True)
        self.assertEqual(run.returncode, int(fail), run.stderr or run.stdout)
        self.assertTrue(run.stdout)
        data = json.loads(run.stdout)
        self.assertEqual(bool(data["errors"]), fail)
        return data

    def test_json(self):
        contract = {"paths": {"/pets/{id}": {"get": {"operationId": "getPet"}}}}
        self.assertFalse(self.check(json.dumps(contract))["warnings"])

    def test_filled_endpoint_template(self):
        template = (SKILL / "assets/api-design-template.md").read_text(encoding="utf8")
        errors = template.split("## 9.")[1].split("## 10.")[0]
        self.assertIn("| Message key | Message lỗi |", errors)
        template = template.replace("<METHOD> <path>", "GET /pets/{id}").replace("<operationId>", "getPet")
        template = template.replace("<nhóm API>", "pets")
        self.file.write_text(re.sub(r"<[^>\n]+>", "Example", template), encoding="utf8")
        self.assertEqual(self.check('{"paths":{"/pets/{id}":{"get":{"operationId":"getPet"}}}}')["matched"], 1)

    def test_message_mapping_in_section_nine(self):
        table = ("| HTTP | Mã lỗi | Message key | Message lỗi | Điều kiện | Cách client xử lý và nguồn |\n"
                 "|---|---|---|---|---|---|\n"
                 "| 400 | INVALID_EMAIL | validation.email | Email không hợp lệ | Sai định dạng | Form |\n")
        for missing in ("validation.email", "Email không hợp lệ", None):
            with self.subTest(missing=missing):
                rows = table.replace(missing, "") if missing else table
                self.file.write_text(self.body.replace("## 10.", rows + "## 10."), encoding="utf8")
                result = self.check(fail=bool(missing))
                if missing:
                    self.assertIn("Message", str(result["errors"]))

    def test_legacy_error_table_warns(self):
        table = "| HTTP | Mã lỗi | Điều kiện |\n|---|---|---|\n| 400 | INVALID_EMAIL | Invalid |\n"
        self.file.write_text(self.body.replace("## 10.", table + "## 10."), encoding="utf8")
        self.assertIn("Message key", str(self.check()["warnings"]))

    def test_yaml_and_reference(self):
        contract = "paths:\n  '/pets/{id}':\n    get:\n      operationId: getPet\n"
        self.assertEqual(self.check(contract)["matched"], 1)
        self.assertTrue(self.check(contract.replace("getPet", "different"), fail=True)["errors"])
        self.check("paths:\n  /pets:\n    $ref: external.yaml", fail=True)

    def test_uncontracted_is_visible(self):
        self.assertTrue(self.check('{"paths":{}}')["warnings"])

    def test_query_example_is_not_part_of_path(self):
        self.file.write_text(self.body.replace("{id}", "{id}?active=1"), encoding="utf8")
        result = self.check('{"paths":{"/pets/{id}":{"get":{"operationId":"getPet"}}}}')
        self.assertEqual(result["matched"], 1)

    def test_duplicate_doc(self):
        (self.tag / "other.md").write_text(self.body, encoding="utf8")
        errors = " ".join(self.check(fail=True)["errors"])
        self.assertIn("getPet", errors)
        self.assertIn("GET /pets/{id}", errors)

    def test_malformed_identity(self):
        self.file.write_text(self.body.replace("getPet", ""), encoding="utf8")
        self.check(fail=True)

    def test_legacy_and_grouped(self):
        self.file.write_text("# `GET /pets`\n`operationId: getPet`", encoding="utf8")
        self.assertTrue(self.check()["warnings"])
        self.file.write_text(self.body.replace("`GET /pets/{id}`", "Group")
                             .replace("`getPet`", "`getPet`, `addPet`"), encoding="utf8")
        self.assertTrue(self.check()["warnings"])

    def test_grouped_compact_ids(self):
        self.file.write_text("# Pets\n`operationId: getPet`\n`operationId: listPets`\n`operationId: addPet`", encoding="utf8")
        result = self.check()
        self.assertEqual(result["operations"], 3)
        self.assertIn("grouped", " ".join(result["warnings"]))

    def test_missing_section(self):
        self.file.write_text(self.body.replace("## 4.", "### 4."), encoding="utf8")
        self.check(fail=True)

    def test_empty_or_filler_section(self):
        for value in ("", "TBD\n", "| Trường | Kiểu |\n|---|---|\n| TBD | TODO |\n"):
            with self.subTest(value=value):
                self.file.write_text(self.body.replace("## 6. Topic\nEvidence\n", "## 6. Topic\n" + value), encoding="utf8")
                self.assertIn("section 6 has no content", str(self.check(fail=True)["errors"]))

    def test_duplicate_contract_id(self):
        self.check('{"paths":{"/a":{"get":{"operationId":"x"}},"/b":{"post":{"operationId":"x"}}}}', fail=True)

    def test_contract_path_mismatch(self):
        self.check('{"paths":{"/a":{"get":{"operationId":"getPet"}}}}', fail=True)
