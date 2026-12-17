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

A verification record holds the aggregate ``hash`` checked, the ``key_id`` that
verified the signature, the runtime ID and version checked, and the identifier of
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

approve(name, version)
======================

Record that the verified version is accepted for rollback, for example after
OEM health policy has judged it. Approval is a decision by an authorized
principal, not a property of the package. ``approve`` requires current
verification, otherwise it returns ``NOT_VERIFIED``. It writes an approval
record with status ``approved`` and the approving principal and time. Approving
an approved version is idempotent.

decline(name, version)
======================

Record that a version is not accepted for rollback, for example after a health
problem. ``decline`` works on any registered version and writes an approval record
with status ``declined``, with the principal and time. It does not change the
selection: declining the active version leaves it active, but the version can no
longer be a rollback target. Declining a declined version is idempotent. A
declined version can be approved again, provided it is verified.

Approval binds to content. Any change that invalidates verification, as described
under States, also removes the approval record of that version, so the version
must be approved again after it is verified again.

Errors: ``NOT_FOUND``, ``NOT_VERIFIED``, ``STORAGE_ERROR``.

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
* ``VERSION_UNSATISFIED``: selected version fails the Load constraint.
* ``INVALID_ARGUMENT``: malformed name/version in non-register calls.
