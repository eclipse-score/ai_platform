..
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

Manifest and OCI/SPDX mapping
#############################

The JSON Schema (draft 2020-12) is in
``score/model_package/schema/manifest.schema.json``. The YAML example in
``score/model_package/examples/tiny-onnx.yaml`` describes a small ONNX
classifier and ``score/model_package/examples/tiny-llm.yaml`` a small causal language
model. All digests are synthetic placeholders; no model binary, signature
or BOM is supplied. Schema validation is not cryptographic verification.

OCI profile
===========

Reuse the OCI Image Manifest structure with ``schemaVersion: 2`` and
``mediaType: application/vnd.oci.image.manifest.v1+json``. This draft proposes
``artifactType: application/vnd.eclipse.score.ai-model.v1`` (not a registered
media type). Store the model package manifest JSON as the config blob with
``mediaType: application/vnd.eclipse.score.ai-model.manifest.v1+json``.
Layers carry model files, the detached signature and SPDX BOM, each addressed
by OCI digest/size and annotated with ``org.opencontainers.image.title`` matching
its relative package path. Do not rely on mutable registry tags for identity.
Reject duplicate paths, missing referenced objects and path traversal.

The signature covers the exact UTF-8 JSON bytes of the config manifest, including
its signature reference, not the OCI envelope or YAML presentation. The detached
signature blob is outside those bytes, avoiding circular signing. Verify the
config digest before signature verification. OEM trust anchors are external.
The YAML example must be serialized to JSON before signing.

The ``files`` list is sorted lexicographically by ASCII path, with unique paths.
Each hash is SHA-256 of that file's raw bytes. The top-level ``hash`` is SHA-256
of UTF-8 records ``path + NUL + hash + LF`` concatenated in that order, with
the literal lowercase ``sha256:`` prefix included in each record.
This commits both names and contents. No model file may be omitted.

The SPDX BOM named by ``bom`` is listed in ``files`` as well, so its digest is
part of the signed aggregate ``hash``. Otherwise the signature would cover the
BOM's path but not its content, and anyone able to write to the staging area
could swap the BOM without invalidating the signature. The detached signature
is outside ``files``, and so are the config manifest and the OCI envelope: the
signature covers the config manifest bytes, so listing that manifest would make
the signed content depend on its own digest.

``settings`` names the model's settings file, for example inference parameters,
thresholds, preprocessing or the operating-domain description. It is required and
must be listed in ``files``, so its digest is part of the signed aggregate ``hash``.
The settings are hashed as raw file bytes, the same as every other package file.
No canonical JSON form is needed, because the settings are not embedded in the
manifest.

``workload_kind`` selects the contract the package must meet. ``tensor_graph``
packages (for example ONNX models) declare ``interface`` with fixed tensor shapes
and dtypes, and must contain a file with ``artifact_format: onnx``. ``causal_lm``
packages (for example gguf language models) declare ``memory_contract`` with
``context_window_max`` (tokens), must not declare ``interface``, and must contain a
file with ``artifact_format: gguf``. ``memory_contract.alignment_bytes`` is optional
for both kinds. ``backend_preference`` is required: an ordered, non-empty list of
backend IDs (for example ``["IGPU", "CPU"]``); the first available backend is used.

The schemas follow the same split. ``schema/manifest.schema.json`` is the package
(image side): it describes what is shipped and declared. The records the runtime
and the approvers produce are separate schemas: ``schema/approval.schema.json`` for
approval predicates and ``schema/verification-record.schema.json`` for verification
records. The admission exchange has an API schema, ``schema/admission.schema.json``.
Its budget values come from the deployment, and their source is not specified here.

``resource_contract`` is an optional, signed declaration of what the model needs:
``memory_bytes_max`` (weights and working memory) and ``latency_ms_max`` (per request).
Like the OCI image spec, which describes what an image is built for and leaves resource
limits to the runtime, the package declares its requirements and the deployment decides
the limits. Whether a declared contract fits a deployment is checked at activation (see
``activate``).

The KV-cache budget is not part of the package. It depends on the device, so it
is checked at Load against the memory that is available at that time (see
Residency). The source of that availability is not yet specified.

``fallback_slot`` is not part of the manifest either: a manifest is signed before
any version is verified or approved, so the rollback target is chosen on the device
by the approval lifecycle.

Schema syntax checks do not enforce ordering, path uniqueness, digest equality,
SemVer comparisons or object existence: verify these at the API boundary.
The same holds for ``bom`` being one of the ``files`` paths.
The ``files[].path`` pattern uses no lookahead, so RE2- and POSIX-ERE-based
validators on constrained targets can apply the schema unchanged.
Patterns must match the whole string: ECMA-262 and RE2 do, but Python's
``re.search``, which jsonschema uses, also accepts a trailing newline
(``"model/tiny.onnx\n"``). Python validators must use full matching.
``signature_scheme`` names the algorithm of the detached signature (``ed25519``
in this profile), and ``key_id`` names the signing key: the first 8 bytes of the
SHA-256 of the raw public key, as 16 lowercase hex characters. Both are signed
with the manifest, so a verifier selects the trust anchor with that ``key_id``
instead of trying every key, and key rotation or several signatures can be
expressed. The key id is a selector, not a trust decision: the signature must
still verify against that key in the OEM trust policy.
``runtime`` is a runtime ID followed by a SemVer requirement: a minimum, for
example ``onnxruntime>=1.17.0``, optionally with an exclusive upper bound, for
example ``onnxruntime>=1.17.0,<2.0.0``. The upper bound lets a package exclude a
known-bad runtime release or a future major version. Runtime compatibility also
includes supported operators and tensor types. Tensor shape entries are positive fixed dimensions or named
dynamic dimensions; an empty shape denotes a scalar. ``safety`` is QM in this
profile. No ASIL claim follows from package verification.

Mapping
=======

.. list-table::
   :header-rows: 1
   :widths: 25 35 40

   * - Package field/object
     - OCI representation
     - SPDX 3.0 AI / Dataset profile mapping
   * - name, version
     - Config identity; optional descriptive annotations
     - Reference to model AI package and its version
   * - hash, files
     - Config commitment; model file layers use OCI SHA-256 descriptors
     - Model artifact references and integrity identifiers
   * - runtime
     - Config constraint; runtime is not bundled by this profile
     - Reference to runtime software and dependency relationship
   * - interface
     - Config input/output tensor descriptors
     - Reference to model metadata; no new SPDX tensor vocabulary
   * - safety, rollback.min_version
     - Signed config policy fields
     - No safety argumentation in BOM
   * - signature, signature_scheme, key_id
     - Reference to detached-signature layer; scheme and key selector are signed config fields
     - Not a replacement for API signature verification
   * - settings
     - Config-referenced file layer, covered by the aggregate hash
     - Model configuration reference
   * - workload_kind, artifact_format, backend_preference
     - Config fields; artifact_format on the matching file layer
     - Model format and runtime selection metadata
   * - interface, memory_contract, resource_contract
     - Config contract fields (tensor shapes, context window, declared resource needs)
     - Reference to model metadata; no new SPDX vocabulary
   * - approval (status per version)
     - Referrer of the package manifest (Sigstore bundle with DSSE envelope)
     - Not part of the package; runtime-side record
   * - bom
     - Reference to SPDX JSON layer
     - SPDX 3.0 AI and Dataset profiles
   * - Dataset provenance
     - Referenced by BOM, not model payload
     - Dataset package references and model training/test relationships
   * - Training information
     - Referenced by BOM
     - AI model training metadata references
   * - Release status
     - Referenced by BOM
     - Reference to release record; OEM vocabulary pending review

The BOM contains references only to model, datasets, runtime, training information
and release status. Do not embed datasets, training records or a safety case.
Use SPDX 3.0 AI and Dataset profiles rather than inventing a parallel BOM format.
The table is a conceptual profile mapping, not a new SPDX serialization schema.

Local validation
================

With ``jsonschema==4.25.1`` and ``PyYAML==6.0.3`` installed, run from the repo root:

.. code-block:: console

   python -m unittest discover -s score/model_package/tests -v
