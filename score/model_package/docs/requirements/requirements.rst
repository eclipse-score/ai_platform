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

Component Requirements
######################

External feature IDs from eclipse-score/score issue #3260 are imported from
score_platform 0.7.4. Its docs-as-code 8.6.0 metamodel uses ``derived_from``
for component-to-feature requirement traceability (not ``satisfies``).
This specification still awaits partner review.

.. comp_req:: Manifest identity
   :id: comp_req__model_package__manifest
   :reqtype: Functional
   :security: YES
   :safety: QM
   :status: valid
   :version: 1
   :derived_from: feat_req__ai_platform__model_lifecycle
   :satisfied_by: comp__model_package

   The component shall accept only packages conforming to the manifest schema and OCI profile with immutable name and SemVer version identities, each bound to the first authentic content registered for it.

   Derivation: ``feat_req__ai_platform__model_lifecycle``.

.. comp_req:: Stage without selection
   :id: comp_req__model_package__stage
   :reqtype: Functional
   :security: YES
   :safety: QM
   :status: valid
   :version: 1
   :derived_from: feat_req__ai_platform__model_lifecycle
   :satisfied_by: comp__model_package

   The component shall register packages without making them loadable or changing selection.

   Derivation: ``feat_req__ai_platform__model_lifecycle``.

.. comp_req:: Verify content
   :id: comp_req__model_package__verify
   :reqtype: Functional
   :security: YES
   :safety: QM
   :status: valid
   :version: 1
   :derived_from: feat_req__ai_platform__model_verification
   :satisfied_by: comp__model_package

   The component shall verify every model file digest, the BOM digest, the aggregate hash, runtime compatibility and the artifact header of each gguf file against the manifest before marking a version verified.

   Derivation: ``feat_req__ai_platform__model_verification``.

.. comp_req:: Authenticate manifest
   :id: comp_req__model_package__signature
   :reqtype: Functional
   :security: YES
   :safety: QM
   :status: valid
   :version: 1
   :derived_from: feat_req__sec_crypt__sig_verification
   :satisfied_by: comp__model_package

   The component shall verify the detached manifest signature using the signature verification feature and OEM trust policy.

   Derivation: ``feat_req__sec_crypt__sig_verification``.

.. comp_req:: Atomic activation
   :id: comp_req__model_package__activate
   :reqtype: Functional
   :security: YES
   :safety: QM
   :status: valid
   :version: 1
   :derived_from: feat_req__ai_platform__model_lifecycle
   :satisfied_by: comp__model_package

   The component shall atomically activate only a currently verified version and preserve selection on failure.

   Derivation: ``feat_req__ai_platform__model_lifecycle``.

.. comp_req:: Bounded rollback
   :id: comp_req__model_package__rollback
   :reqtype: Functional
   :security: YES
   :safety: QM
   :status: valid
   :version: 1
   :derived_from: feat_req__ai_platform__model_lifecycle
   :satisfied_by: comp__model_package

   The component shall roll back only to a verified predecessor whose latest valid approval is approved, respecting the active manifest's rollback.min_version.

   Derivation: ``feat_req__ai_platform__model_lifecycle``.

.. comp_req:: Active-only loading
   :id: comp_req__model_package__load
   :reqtype: Functional
   :security: YES
   :safety: QM
   :status: valid
   :version: 1
   :derived_from: feat_req__ai_platform__model_verification
   :satisfied_by: comp__model_package

   The component shall resolve Load only to the active verified version satisfying its constraint.

   Derivation: ``feat_req__ai_platform__model_verification``.

.. comp_req:: AI BOM reference
   :id: comp_req__model_package__bom
   :reqtype: Functional
   :security: YES
   :safety: QM
   :status: valid
   :version: 1
   :derived_from: feat_req__ai_platform__model_verification
   :satisfied_by: comp__model_package

   The component shall require a referenced SPDX 3.0 AI and Dataset profile BOM, covered by a digest in the manifest's files list, with references to model, datasets, runtime, training information and release status, excluding safety argumentation.

   Derivation: ``feat_req__ai_platform__model_verification``.

.. comp_req:: Approval by authorized approver
   :id: comp_req__model_package__approval
   :reqtype: Functional
   :security: YES
   :safety: QM
   :status: valid
   :version: 1
   :derived_from: feat_req__ai_platform__model_lifecycle
   :satisfied_by: comp__model_package

   The component shall accept an approval or decline only as a DSSE-signed in-toto attestation, signed with a certificate that chains to an approver CA in the OEM trust policy and is listed there for the approver role, whose predicate hash equals the stored aggregate hash, and shall use only versions whose latest valid approval is ``approved`` as rollback targets.

   Derivation: ``feat_req__ai_platform__model_lifecycle``.

.. comp_req:: Remove version
   :id: comp_req__model_package__remove
   :reqtype: Functional
   :security: NO
   :safety: QM
   :status: valid
   :version: 1
   :derived_from: feat_req__ai_platform__model_lifecycle
   :satisfied_by: comp__model_package

   The component shall remove a registered or inactive version in one atomic step, shall refuse to remove the active version or the current rollback target, and shall keep the aggregate hash of a removed version bound to its name and version.

   Derivation: ``feat_req__ai_platform__model_lifecycle``.

.. comp_req:: Hashed model settings
   :id: comp_req__model_package__settings
   :reqtype: Functional
   :security: YES
   :safety: QM
   :status: valid
   :version: 1
   :derived_from: feat_req__ai_platform__model_verification
   :satisfied_by: comp__model_package

   The component shall require a settings file for every package, listed in the manifest's files list, so that its digest is covered by the aggregate hash and the signature before a version is marked verified.

   Derivation: ``feat_req__ai_platform__model_verification``.

.. comp_req:: Residency budget
   :id: comp_req__model_package__residency
   :reqtype: Functional
   :security: NO
   :safety: QM
   :status: valid
   :version: 1
   :derived_from: feat_req__ai_platform__model_lifecycle
   :satisfied_by: comp__model_package

   The component shall keep the memory of loaded versions within a configured byte budget, evict only versions that are evictable in priority and least-recently-used order, never evict the active version or the rollback target, and refuse a Load that cannot fit after eviction.

   Derivation: ``feat_req__ai_platform__model_lifecycle``.

.. comp_req:: Workload contract
   :id: comp_req__model_package__workload
   :reqtype: Functional
   :security: YES
   :safety: QM
   :status: valid
   :version: 1
   :derived_from: feat_req__ai_platform__model_verification
   :satisfied_by: comp__model_package

   The component shall accept a package only if its artifact formats and contract fields match its workload kind, and shall check the header of each gguf file against the manifest before marking the version verified.

   Derivation: ``feat_req__ai_platform__model_verification``.

.. comp_req:: Staging recovery
   :id: comp_req__model_package__recovery
   :reqtype: Functional
   :security: NO
   :safety: QM
   :status: valid
   :version: 1
   :derived_from: feat_req__ai_platform__model_lifecycle
   :satisfied_by: comp__model_package

   The component shall expose no registered record from a failed or interrupted registration, and shall remove leftover staging content for an identity before registering it again.

   Derivation: ``feat_req__ai_platform__model_lifecycle``.

.. comp_req:: Admission before activation
   :id: comp_req__model_package__admission
   :reqtype: Functional
   :security: NO
   :safety: QM
   :status: valid
   :version: 1
   :derived_from: feat_req__ai_platform__model_lifecycle
   :satisfied_by: comp__model_package

   The component shall record a package's declared resource contract, shall run the deployment admission check before activation, and shall keep the previously active version active, without recording the candidate in the activation history, when the check fails.

   Derivation: ``feat_req__ai_platform__model_lifecycle``.
