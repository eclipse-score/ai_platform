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

Inactive means previously active and still verified. At most one version per
name is active. Failed calls preserve the active selection. Verification
records bind immutable content, runtime and trust policy; changes to any of
these invalidate verification, including for an active version.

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

Errors: ``NOT_FOUND``, ``SIGNATURE_INVALID``, ``HASH_MISMATCH``,
``RUNTIME_INCOMPATIBLE``, ``STORAGE_ERROR``.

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

Errors: ``NOT_FOUND``, ``NOT_VERIFIED``, ``ROLLBACK_FORBIDDEN``, ``STORAGE_ERROR``.

rollback(name)
==============

Choose the most recent previously active, currently verified version approved
as last known good by OEM health policy. Activation alone does not prove health;
approval is integration policy, not a fifth lifecycle call. The candidate must
be at least the current active manifest's signed ``rollback.min_version``
using SemVer precedence. Never use only the candidate's floor. Switch using
activation's atomic semantics. No active selection or eligible predecessor
returns ``NO_ROLLBACK_TARGET``; a predecessor below the floor returns
``ROLLBACK_FORBIDDEN``.

Errors: ``NO_ROLLBACK_TARGET``, ``ROLLBACK_FORBIDDEN``, ``NOT_VERIFIED``,
``STORAGE_ERROR``.

Load integration
================

``Load(ModelId id, VersionConstraint constraint)`` resolves only the active,
currently verified version satisfying the constraint. No selection returns
``NO_ACTIVE_VERSION``; stale verification returns ``NOT_VERIFIED``; constraint
mismatch returns ``VERSION_UNSATISFIED``. Load never implicitly registers,
activates, rolls back or selects an inactive version.

Residency
=========

A loaded version occupies memory until it is unloaded. Residency is governed by a
byte budget that the deployment configures. Each loaded version reports its
resident bytes (weights and working set), the time of its last use, a priority
and whether it may be evicted at this moment. A version may not be evicted while
it has in-flight requests, or while it is inside a warm-up window.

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
* ``RESIDENCY_EXHAUSTED``: the budget cannot be met even after eviction.
* ``VERSION_UNSATISFIED``: selected version fails the Load constraint.
* ``INVALID_ARGUMENT``: malformed name/version in non-register calls.
