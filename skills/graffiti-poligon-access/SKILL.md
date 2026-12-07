---
name: graffiti-poligon-access
description: Use approved Graffiti Poligon sessions and KeePassXC-backed service access for test workflows. Use when desktop sign-in, a locked vault, or a Poligon receipt approval blocks a task.
license: MIT
metadata:
  author: philipgierszal
  compatibility: Git and Python 3.10+ for validation. Execution uses a supported Graffiti client or the project's configured Poligon API runner and credential reader.
---

# Graffiti Poligon access

Read the current project runbook and assignment. Identify the authorized test target, acting role, genuine record, permitted action, and evidence the task needs. Use the documented Poligon launcher, Graffiti API route, or Test B2B site. Stop before sending credentials or making an ERP call if the verified target differs from the authorized test environment. A successful health probe establishes reachability.

## Select the access path

| What the task needs | Access path |
| --- | --- |
| A native screen, action, or screenshot | Reuse an authorized signed-in session. Verify the actual company and acting role in the client before operating. Check sign-in through window titles or a documented status probe that reads window metadata only. Keep the client accessibility tree unread while sign-in is pending or uncertain. Accessibility output can expose unmasked login fields. Once sign-in is verified, use the installed computer-use skill. |
| A supported read or write, or an explicitly approved API stand-in | Use the released, scoped Poligon service client. Prefer an already provisioned agent runner when it has the required access. |
| A native login prompt and no signed-in session | If the installed tool blocks native sign-in, that boundary applies to alternative tools and forks. Check for an approved equivalent service action before interrupting the owner. If the task requires native evidence, keep that part pending and continue the independent checks. An attended workspace login can use KeePassXC's user-triggered password-only Auto-Type with the approved role selected. |

## Authenticate service calls

Choose the access path before reading a credential. Use an already approved and provisioned runner when it covers the action, even if the workstation vault is locked. Use the project's existing reader under `keepassxc-agent-secrets`. Select the registered service and its pinned entry. Pass the credential in memory to the supported client after verifying target identity and trust. Use the least scope for the task.

An approved agents-only server vault provides access only for its configured test service identities. If access is still missing, hand the exact scope and record to the authorized operator in the assigned issue. Report the outcome and public identifiers without exposing credential material.

## Verify the action

Use the released contract and actual approved records. For a Graffiti API write, verify the record and required business checks, retain its assigned idempotency key, submit through the approved client, and poll the caller-owned Operation. After an uncertain response, reconcile through the original client and key. Proceed with another submission only after the outcome is known and the contract permits the next action. Verify the terminal result and native readback before reporting success.

For a supplier receipt, use the released approval route as a stand-in only when the assignment allows it. Check the exact draft, linked purchase order, approved actor, and required passed quality evidence. After execution, record the Operation, issued receipt and lines, and Odoo readback. Record the observed desktop steps when the task also requires a native trace.
