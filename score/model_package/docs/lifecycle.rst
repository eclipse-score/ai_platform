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

Lifecycle API
#############

Names are model IDs; versions are exact SemVer strings. Operations for one name
are serialized. A (name, version) identity is immutable. Calls return success
with the affected identity or one of the errors below. Errors expose no
cryptographic details or internal paths.

States
======

.. code-block:: text

   absent --register--> registered --verify--> verified --activate--> active
                                                                  |
                                             inactive <--replace--+
                                                |
                                                +--activate--> active

Approval is a separate status per version, independent of selection:

.. code-block:: text

   none      --approve (verified)-->  approved
   none      --decline------------->  declined
   approved  --decline------------->  declined
   declined  --approve (verified)-->  approved

Inactive means previously active and still verified. At most one version per
name is active. Failed calls preserve the active selection. Verification
records bind immutable content, runtime and trust policy; changes to any of
these invalidate verification, including for an active version.

A verification record is specified in ``schema/verification-record.schema.json``. It
holds the aggregate ``hash`` checked, the ``key_id`` that verified the signature, the runtime ID and version checked, and the identifier of
the trust policy used. Two implementations that agree on these fields can share a
store. Load compares the installed runtime version with the recorded one.

register(package)
=================

Stage the OCI package on target. Validate manifest schema, identity and required
referenced objects before publishing a registered record. Partial staging is
invisible. Registration does not establish authenticity. Identical registration
is idempotent; different content with the same identity is rejected only if
the stored copy is authentic (below).
A ``bom`` that is not listed in ``files`` is ``INVALID_PACKAGE``.

An identity binds to authentic content: the stored copy is authentic if its
signature verifies against the OEM trust policy and its digests match. Without
this rule the first upload of an identity wins whatever it is: a copy with a
valid signature but an edited model file registers, fails verification, and
makes the genuine package look like an identical re-registration (store
poisoning), while an unsigned upload turns every later genuine one into a
conflict (squatting).

Once an identity has been authenticated, the implementation keeps the manifest
digest of that first authentic registration outside the replaceable copy. A
stored copy that is no longer authentic (for example, damaged in storage) is
replaced only by an upload whose manifest digest equals that recorded digest,
so a repair restores the same content and never different content under the
same identity. Any verification record for that version is invalidated. An
identity that was never authenticated, such as an unsigned squatting upload,
is replaced by the next upload.

Recovery from a failed or interrupted registration. Staging writes to an area that
no other operation can see. A registration that fails or is interrupted before its
publish step leaves no registered record. The implementation removes leftover
staging content for an identity before it registers that identity again, either
at the next start or at the next register call for it. A retry of a failed
registration is a new registration: it does not reuse leftover staging content.

Errors: ``INVALID_PACKAGE``, ``IDENTITY_CONFLICT``, ``STORAGE_ERROR``.

verify(name, version)
=====================

Verify the detached manifest signature through
``feat_req__sec_crypt__sig_verification`` and OEM trust policy. Recompute every
model file digest and the aggregate hash and check the installed runtime against
the runtime constraint. Mark verified only after every check succeeds.
Re-verifying unchanged content is idempotent. Failure leaves registered content
unverified and invalidates any prior verification record for that version.
The BOM is listed in ``files``, so its digest is recomputed like a model file's.
For each ``files`` entry with ``artifact_format: gguf``, verify reads the file header and
checks the magic, the supported format version, and that the context length in the
header covers ``memory_contract.context_window_max``. A mismatch fails with
``ARTIFACT_INCOMPATIBLE``. Verify does not check memory against any budget: the
KV-cache requirement is checked at Load time, see Residency.

Errors: ``NOT_FOUND``, ``SIGNATURE_INVALID``, ``HASH_MISMATCH``,
``RUNTIME_INCOMPATIBLE``, ``ARTIFACT_INCOMPATIBLE``, ``STORAGE_ERROR``.

approve and decline
===================

Approval is a decision by an approver, not a property of the package, and it is
never written by the device on its own authority. An approval is an in-toto
Statement in a DSSE envelope, signed with the approver's certificate. It is
stored as an OCI referrer of the package manifest (``subject``) in the layout
that cosign uses for attestations with the OCI 1.1 referrers API: the
``artifactType`` and the layer media type are
``application/vnd.dev.sigstore.bundle.v0.3+json``, the layer is a Sigstore bundle
carrying the DSSE envelope, and the manifest annotations are
``dev.sigstore.bundle.content: dsse-envelope`` and
``dev.sigstore.bundle.predicateType``. The predicate is
``schema/approval.schema.json`` and its ``predicateType`` is
``https://eclipse-score.github.io/model-package/approval/v1``. The statement
``subject`` is the aggregate ``hash`` of the package.

``approve(name, version, bundle)`` and ``decline(name, version, bundle)`` import
such a bundle. The device verifies it, then stores it next to the version. The
predicate ``status`` is ``approved`` or ``declined``. The predicate ``hash`` must
equal the stored aggregate hash of that version.

Approver authentication: the approver signs with an ECDSA P-256 key whose
certificate must

* chain to an approver CA listed in the OEM trust policy, and
* be listed in the trust policy for the role named in ``approver.role``, by its
  SHA-256 fingerprint ``approver.cert_sha256`` (the DER encoding of the leaf
  certificate).

The fingerprint in the predicate must equal the fingerprint of the signing
certificate. Otherwise the bundle is refused with ``SIGNATURE_INVALID``. A bundle
with a wrong hash is refused with ``HASH_MISMATCH``.

The current approval status of a version is the valid bundle with the latest
``decided_at``. If two valid bundles carry the same ``decided_at``, a decline
wins. An approval binds to the aggregate hash: if the content changes, no bundle
matches it, so no removal is needed. Re-verification alone does not change the
approval.

Approving an approved version and declining a declined version are idempotent.
Declining does not change the selection: declining the active version leaves it
active, but the version can no longer be a rollback target. A declined version
can be approved again by a newer bundle, provided it is verified.

Errors: ``NOT_FOUND``, ``NOT_VERIFIED``, ``SIGNATURE_INVALID``, ``HASH_MISMATCH``,
``STORAGE_ERROR``.

activate(name, version)
=======================

Require current verification. Atomically persist and switch selection; the
previous active version becomes inactive. New loads see either old or new
selection, never partial state; existing handles may finish on their pinned
version. After restart, selection and recovery metadata reflect the old or
new complete transaction. Activating the current verified selection is idempotent.
Activation is subject to the same floor as rollback: a version below the signed
``rollback.min_version`` of the currently active manifest, compared with SemVer
precedence, is refused with ``ROLLBACK_FORBIDDEN``. Without this, activation
could downgrade past the floor that rollback enforces.
Before the switch, the deployment may run an admission check on the candidate. The
exchange is specified in ``schema/admission.schema.json``. The request carries the
candidate's name, version, hash and declared ``resource_contract``, and the budget
values the deployment supplies. Where those values come from is not specified here.
Each declared limit is compared with the budget value of the same meaning, as the
deployment maps them. A declared limit without a budget value is rejected with
``MISSING_BUDGET`` (fail closed). The result is ``accept`` or ``reject`` with reasons
``MEMORY``, ``LATENCY`` or ``MISSING_BUDGET``. If the check fails, activation fails with
``ADMISSION_REJECTED``, the previously active version stays active, and the
candidate is not recorded in the activation history, so rollback cannot select it.

Errors: ``NOT_FOUND``, ``NOT_VERIFIED``, ``ROLLBACK_FORBIDDEN``, ``ADMISSION_REJECTED``,
``STORAGE_ERROR``.

rollback(name)
==============

Choose the most recent previously active version that is currently verified and
has approval status ``approved`` (see ``approve``). A declined or unapproved
version is not eligible. Activation alone does not prove health. The candidate
must be at least the current active manifest's signed ``rollback.min_version``
using SemVer precedence. Never use only the candidate's floor. Switch using
activation's atomic semantics. No active selection or eligible predecessor
returns ``NO_ROLLBACK_TARGET``; a predecessor below the floor returns
``ROLLBACK_FORBIDDEN``.

Errors: ``NO_ROLLBACK_TARGET``, ``ROLLBACK_FORBIDDEN``, ``NOT_VERIFIED``,
``STORAGE_ERROR``.

remove(name, version)
=====================

Remove a registered or inactive version from the store. The active version and
the version that rollback would select now are refused with ``VERSION_IN_USE``.
The identity record keeps the aggregate hash of the removed version, so the same
name and version can only be registered again with the same bytes: an identity
outlives its files. Removal takes effect in one atomic step before the files are
deleted, so an interrupted removal leaves no partial package.

Errors: ``NOT_FOUND``, ``VERSION_IN_USE``, ``STORAGE_ERROR``.

Load integration
================

``Load(ModelId id, VersionConstraint constraint)`` resolves only the active,
currently verified version satisfying the constraint. No selection returns
``NO_ACTIVE_VERSION``; stale verification returns ``NOT_VERIFIED``; constraint
mismatch returns ``VERSION_UNSATISFIED``. Load never implicitly registers,
activates, rolls back or selects an inactive version.

``VersionConstraint`` is one of ``*`` (any version), ``=X.Y.Z`` (exactly that
version), ``>=X.Y.Z`` (at least that version) or ``^X.Y.Z`` (at least that
version with the same major version). Versions compare with SemVer precedence.
An invalid constraint is ``INVALID_ARGUMENT``.

Residency
=========

A loaded version occupies memory until it is unloaded. Residency is governed by a
byte budget. Where the budget comes from is not yet defined: until the device
state that reports available memory is specified, the deployment configures it.
The budget is not part of the package.

A causal language model also needs KV-cache memory that grows with the context
window. At Load, the KV-cache size is computed from the gguf header (block count,
KV head count, head dimensions) for the context window in the manifest, and that
size is added to the version's footprint before the budget check. If the sum does
not fit after eviction, Load fails with ``RESIDENCY_EXHAUSTED``.

Each loaded version reports its resident bytes (weights and working set), the time
of its last use, a priority and whether it may be evicted at this moment. A version
may not be evicted while it has in-flight requests, or while it is inside a warm-up
window.

When a Load would exceed the budget, eviction runs in two passes over the loaded
versions, lowest priority first and, within a priority, least recently used first.
The first pass releases working memory that does not require unloading, if the
version supports it. The second pass unloads evictable versions. The active version
and the current rollback target are never evicted. A candidate that is being
activated is pinned until activation completes. If the budget still cannot be met
after eviction, the Load fails with ``RESIDENCY_EXHAUSTED``, and no selection
changes.

Concurrent Load calls for the same verified version share one load. Later callers
wait for that load; they do not start another one. The slow part of a load does
not hold the lock that protects the residency table.

This design follows the residency and eviction approach of the JibarOS runtime
(``oird``, ``runtime/budget.h`` and ``runtime/resource.h``, Apache-2.0). The
specification describes behavior only and does not reuse that code.

Error codes
===========

* ``INVALID_PACKAGE``: malformed manifest, unsupported profile or missing object.
* ``IDENTITY_CONFLICT``: immutable identity already has different, authentic content.
* ``NOT_FOUND``: requested identity is not registered.
* ``SIGNATURE_INVALID``: missing, untrusted or invalid signature.
* ``HASH_MISMATCH``: model file or aggregate digest differs.
* ``RUNTIME_INCOMPATIBLE``: installed runtime cannot satisfy the constraint.
* ``NOT_VERIFIED``: no current successful verification.
* ``STORAGE_ERROR``: staging or atomic persistence failed.
* ``NO_ROLLBACK_TARGET``: no approved predecessor available.
* ``ROLLBACK_FORBIDDEN``: predecessor, or the activated version, is below the signed floor.
* ``NO_ACTIVE_VERSION``: no selected version exists.
* ``VERSION_IN_USE``: the version is active or is the current rollback target.
* ``RESIDENCY_EXHAUSTED``: the budget cannot be met even after eviction.
* ``ARTIFACT_INCOMPATIBLE``: an artifact header does not match the manifest.
* ``ADMISSION_REJECTED``: the deployment admission check refused the candidate on resources or latency.
* ``VERSION_UNSATISFIED``: selected version fails the Load constraint.
* ``INVALID_ARGUMENT``: malformed name/version in non-register calls.
