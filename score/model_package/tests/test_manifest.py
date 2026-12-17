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
import itertools
import json
from pathlib import Path
import re
import unittest

from jsonschema import Draft202012Validator
import yaml


ROOT = Path(__file__).resolve().parents[1]


class ManifestTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        schema = json.loads((ROOT / "schema/manifest.schema.json").read_text())
        Draft202012Validator.check_schema(schema)
        cls.validator = Draft202012Validator(schema)
        cls.example = yaml.safe_load((ROOT / "examples/tiny-onnx.yaml").read_text())

    def test_example(self):
        self.validator.validate(self.example)

    def test_example_api_boundary_rules(self):
        # JSON Schema cannot compare fields, so these rules belong to the API
        # boundary (packaging.rst); the example must still follow them.
        paths = [entry["path"] for entry in self.example["files"]]
        self.assertEqual(paths, sorted(paths))
        self.assertEqual(len(paths), len(set(paths)))
        self.assertIn(self.example["bom"], paths, "the BOM needs a file digest")
        self.assertNotIn(self.example["signature"], paths, "the signature stays outside files")
        self.assertIn(self.example["settings"], paths, "the settings need a file digest")

    def test_empty(self):
        self.assertFalse(self.validator.is_valid({}))

    def test_missing_fields(self):
        optional = {"resource_contract"}
        for field in self.example:
            if field in optional:
                continue
            with self.subTest(field=field):
                manifest = copy.deepcopy(self.example)
                del manifest[field]
                self.assertFalse(self.validator.is_valid(manifest))

    def test_invalid_values(self):
        for field, value in [
            ("version", "01.0.0"),
            ("version", "1.0"),
            ("hash", "sha256:not-a-digest"),
            ("runtime", "onnxruntime"),
            ("runtime", "onnxruntime>=1.17.0,<"),
            ("runtime", "onnxruntime>=1.17.0,>=2.0.0"),
            ("signature_scheme", "rsa"),
            ("key_id", "0123"),
            ("files", []),
            ("safety", "ASIL_B"),
            ("signature", ""),
            ("bom", ""),
            ("rollback", {"min_version": "latest"}),
            ("interface", {"inputs": [], "outputs": []}),
            ("unexpected", True),
        ]:
            with self.subTest(field=field, value=value):
                manifest = copy.deepcopy(self.example)
                manifest[field] = value
                self.assertFalse(self.validator.is_valid(manifest))

    def test_workload_contracts(self):
        llm = yaml.safe_load((ROOT / "examples/tiny-llm.yaml").read_text())
        self.assertTrue(self.validator.is_valid(llm))
        for name, mutate in [
            ("causal without memory contract", lambda m: m.pop("memory_contract")),
            ("causal without context limit", lambda m: m["memory_contract"].pop("context_window_max")),
            ("causal with kv budget", lambda m: m["memory_contract"].update(kv_cache_bytes_max=1)),
            ("causal with tensor interface", lambda m: m.update(interface={
                "inputs": [{"name": "x", "dtype": "float32", "shape": [1]}],
                "outputs": [{"name": "y", "dtype": "float32", "shape": [1]}],
            })),
            ("causal without gguf file", lambda m: m["files"][2].pop("artifact_format")),
            ("causal with onnx only", lambda m: m["files"][2].update(artifact_format="onnx")),
            ("unknown workload", lambda m: m.update(workload_kind="diffusion")),
            ("empty backends", lambda m: m.update(backend_preference=[])),
            ("lowercase backend", lambda m: m.update(backend_preference=["cpu"])),
            ("unknown artifact format", lambda m: m["files"][2].update(artifact_format="pytorch")),
        ]:
            with self.subTest(case=name):
                manifest = copy.deepcopy(llm)
                mutate(manifest)
                self.assertFalse(self.validator.is_valid(manifest))

        tensor_as_causal = copy.deepcopy(self.example)
        tensor_as_causal["workload_kind"] = "causal_lm"
        self.assertFalse(self.validator.is_valid(tensor_as_causal))
        tensor_without_interface = copy.deepcopy(self.example)
        tensor_without_interface.pop("interface")
        self.assertFalse(self.validator.is_valid(tensor_without_interface))

    def test_resource_contract(self):
        for contract in [{"memory_bytes_max": 1}, {"latency_ms_max": 0.5}, {}]:
            with self.subTest(contract=contract):
                manifest = copy.deepcopy(self.example)
                manifest["resource_contract"] = contract
                self.assertTrue(self.validator.is_valid(manifest))
        for contract in [{"memory_bytes_max": 0}, {"latency_ms_max": 0}, {"cpu_cores": 2}]:
            with self.subTest(contract=contract):
                manifest = copy.deepcopy(self.example)
                manifest["resource_contract"] = contract
                self.assertFalse(self.validator.is_valid(manifest))

    def test_invalid_tensor_and_path(self):
        for shape in [[0], [-1], [None]]:
            manifest = copy.deepcopy(self.example)
            manifest["interface"]["inputs"][0]["shape"] = shape
            self.assertFalse(self.validator.is_valid(manifest))
        for path in [
            "../tiny.onnx", "/tiny.onnx", "model/../tiny.onnx", ".", "..", "./tiny.onnx",
            "model/.", "model/..", "model//tiny.onnx", "model/", "",
        ]:
            manifest = copy.deepcopy(self.example)
            manifest["files"][0]["path"] = path
            self.assertFalse(self.validator.is_valid(manifest), path)
        for path in [".hidden/tiny.onnx", "model/v1.2/tiny.onnx", "model/...", "a-b_c.d"]:
            manifest = copy.deepcopy(self.example)
            manifest["files"][0]["path"] = path
            self.assertTrue(self.validator.is_valid(manifest), path)

    def test_path_rule_without_lookahead(self):
        # RE2 and POSIX ERE have no lookaround; the pattern must not need it.
        files = self.validator.schema["properties"]["files"]
        pattern = files["items"]["properties"]["path"]["pattern"]
        for construct in ("(?=", "(?!", "(?<=", "(?<!"):
            self.assertNotIn(construct, pattern)

        # The pattern accepts exactly the paths the prose rule allows: relative,
        # "/"-separated, no empty, "." or ".." segment. Checked for every string
        # of up to six characters over a small alphabet.
        def allowed(path):
            segments = path.split("/")
            return all(
                s not in ("", ".", "..") and re.fullmatch(r"[A-Za-z0-9_.-]+", s) for s in segments
            )

        compiled = re.compile(pattern)
        for length in range(7):
            for chars in itertools.product("a._-/", repeat=length):
                path = "".join(chars)
                self.assertEqual(bool(compiled.fullmatch(path)), bool(allowed(path)), repr(path))

        # Whole-string matching: a trailing newline must not pass.
        self.assertIsNone(compiled.fullmatch("model/tiny.onnx\n"))
        self.assertIsNone(compiled.fullmatch("model/tiny.onnx\n\n"))


if __name__ == "__main__":
    unittest.main()
