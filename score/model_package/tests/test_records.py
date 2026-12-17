# *******************************************************************************
# Copyright (c) 2026 Contributors to the Eclipse Foundation
#
# See the NOTICE file(s) distributed with this work for additional
# information regarding copyright ownership.
#
# This program and the accompanying materials are made available under the
# terms of the Apache License Version 2.0 which is available at
# https://www.apache.org/licenses/LICENSE-2.0
#
# SPDX-License-Identifier: Apache-2.0
# *******************************************************************************
import copy
import json
from pathlib import Path
import unittest

from jsonschema import Draft202012Validator


ROOT = Path(__file__).resolve().parents[1]


class ApprovalTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        schema = json.loads((ROOT / "schema/approval.schema.json").read_text())
        Draft202012Validator.check_schema(schema)
        cls.validator = Draft202012Validator(schema)
        cls.record = {
            "name": "tiny-classifier",
            "version": "1.0.0",
            "hash": "sha256:" + "1" * 64,
            "status": "approved",
            "approver": {"cert_sha256": "0" * 64, "role": "health-approver"},
            "decided_at": "2026-12-17T10:00:00Z",
        }

    def test_approved_and_declined(self):
        self.assertTrue(self.validator.is_valid(self.record))
        declined = dict(self.record, status="declined")
        self.assertTrue(self.validator.is_valid(declined))

    def test_invalid_values(self):
        for field, value in [
            ("status", "pending"),
            ("status", "revoked"),
            ("approver", "health-policy"),
            ("approver", {"cert_sha256": "0123", "role": "health-approver"}),
            ("approver", {"cert_sha256": "0" * 64, "role": ""}),
            ("approver", {"cert_sha256": "0" * 64}),
            ("version", "1.0"),
            ("hash", "sha256:short"),
            ("decided_at", "17.12.2026"),
            ("decided_at", "2026-12-17T10:00:00"),
            ("unexpected", True),
        ]:
            with self.subTest(field=field, value=value):
                record = copy.deepcopy(self.record)
                record[field] = value
                self.assertFalse(self.validator.is_valid(record))

    def test_missing_fields(self):
        for field in self.record:
            with self.subTest(field=field):
                record = copy.deepcopy(self.record)
                del record[field]
                self.assertFalse(self.validator.is_valid(record))


if __name__ == "__main__":
    unittest.main()


class VerificationRecordTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        schema = json.loads((ROOT / "schema/verification-record.schema.json").read_text())
        Draft202012Validator.check_schema(schema)
        cls.validator = Draft202012Validator(schema)
        cls.record = {
            "name": "tiny-classifier",
            "version": "1.0.0",
            "hash": "sha256:" + "1" * 64,
            "key_id": "0123456789abcdef",
            "runtime": {"id": "onnxruntime", "version": "1.17.0"},
            "trust_policy_id": "oem-policy-2026",
            "verified_at": "2026-12-17T10:00:00Z",
        }

    def test_valid(self):
        self.assertTrue(self.validator.is_valid(self.record))

    def test_invalid_values(self):
        for field, value in [
            ("key_id", "0123"),
            ("hash", "sha256:short"),
            ("runtime", {"id": "onnxruntime"}),
            ("runtime", {"id": "onnxruntime", "version": "1.17", "extra": 1}),
            ("trust_policy_id", ""),
            ("verified_at", "17.12.2026"),
            ("unexpected", True),
        ]:
            with self.subTest(field=field, value=value):
                record = copy.deepcopy(self.record)
                record[field] = value
                self.assertFalse(self.validator.is_valid(record))

    def test_missing_fields(self):
        for field in self.record:
            with self.subTest(field=field):
                record = copy.deepcopy(self.record)
                del record[field]
                self.assertFalse(self.validator.is_valid(record))



class AdmissionApiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        schema = json.loads((ROOT / "schema/admission.schema.json").read_text())
        Draft202012Validator.check_schema(schema)
        cls.validator = Draft202012Validator(schema)
        cls.request = {
            "schema_version": "0",
            "candidate": {
                "name": "tiny-classifier",
                "version": "1.0.0",
                "hash": "sha256:" + "1" * 64,
                "resource_contract": {"memory_bytes_max": 67108864, "latency_ms_max": 5},
            },
            "budget": {"memory_bytes": 268435456, "latency_ms": 10},
        }

    def test_request_and_results(self):
        self.assertTrue(self.validator.is_valid(self.request))
        self.assertTrue(self.validator.is_valid({"schema_version": "0", "decision": "accept"}))
        self.assertTrue(self.validator.is_valid(
            {"schema_version": "0", "decision": "reject", "reasons": ["LATENCY"]}))

    def test_invalid(self):
        bad_request = copy.deepcopy(self.request)
        bad_request["budget"] = {}
        self.assertFalse(self.validator.is_valid(bad_request))
        bad_request = copy.deepcopy(self.request)
        bad_request["budget"]["Memory Bytes"] = 1
        self.assertFalse(self.validator.is_valid(bad_request))
        bad_request = copy.deepcopy(self.request)
        bad_request["schema_version"] = "1"
        self.assertFalse(self.validator.is_valid(bad_request))
        self.assertFalse(self.validator.is_valid({"schema_version": "0", "decision": "reject"}))
        self.assertFalse(self.validator.is_valid(
            {"schema_version": "0", "decision": "accept", "reasons": ["MEMORY"]}))
        self.assertFalse(self.validator.is_valid(
            {"schema_version": "0", "decision": "reject", "reasons": ["CPU"]}))
