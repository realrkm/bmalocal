---
name: bmalocal-server-backend
description: >-
  Anvil server modules: @anvil.server.callable functions, authentication,
  session handling, and business-rule validation for BMALocal. Use when
  adding/modifying RPC endpoints, user permissions, Job Card/Invoice/Contact
  business logic, or anything under server_code/.
---

# BMALocal Server Backend Development

This skill governs all backend business logic, `@anvil.server.callable` endpoints, authentication checks, role permissions, and transaction handling across the domain modules under `server_code/` ([_common.py](file:///d:/BMAAutoAccessories/venv/Lib/site-packages/BMALocal/server_code/_common.py), [job_cards.py](file:///d:/BMAAutoAccessories/venv/Lib/site-packages/BMALocal/server_code/job_cards.py), [users.py](file:///d:/BMAAutoAccessories/venv/Lib/site-packages/BMALocal/server_code/users.py), [technician_portal.py](file:///d:/BMAAutoAccessories/venv/Lib/site-packages/BMALocal/server_code/technician_portal.py), [quotations.py](file:///d:/BMAAutoAccessories/venv/Lib/site-packages/BMALocal/server_code/quotations.py), [invoices.py](file:///d:/BMAAutoAccessories/venv/Lib/site-packages/BMALocal/server_code/invoices.py), [inventory.py](file:///d:/BMAAutoAccessories/venv/Lib/site-packages/BMALocal/server_code/inventory.py), [people.py](file:///d:/BMAAutoAccessories/venv/Lib/site-packages/BMALocal/server_code/people.py), [reports.py](file:///d:/BMAAutoAccessories/venv/Lib/site-packages/BMALocal/server_code/reports.py), [dashboard.py](file:///d:/BMAAutoAccessories/venv/Lib/site-packages/BMALocal/server_code/dashboard.py), re-exported through [BMALocal.py](file:///d:/BMAAutoAccessories/venv/Lib/site-packages/BMALocal/server_code/BMALocal.py)) and [modAnalytics.py](file:///d:/BMAAutoAccessories/venv/Lib/site-packages/BMALocal/server_code/modAnalytics.py).

---

## 1. RPC Contract & Function Conventions

Every `@anvil.server.callable` function must follow this structure:

```python
@anvil.server.callable()
def update_job_status(job_id, new_status, notes=None):
    """
    Update JobCard status with state validation and audit logging.
    
    Args:
        job_id (int): Primary key in tbl_jobcarddetails.
        new_status (str): Target status string.
        notes (str, optional): Status change remark.
    Returns:
        dict: {"success": bool, "job_id": int, "status": str, "updated_at": str}
    """
    # 1. AuthZ Gate
    user = _require_role("Admin", "Manager", "Technician")
    
    # 2. Input Validation
    if not isinstance(job_id, int) or job_id <= 0:
        raise ValueError("Invalid job_id provided.")
    allowed_statuses = {"Draft", "In-Service", "Ready for QC", "Completed", "Invoiced", "Cancelled"}
    if new_status not in allowed_statuses:
        raise ValueError(f"Status '{new_status}' is not a valid status.")

    # 3. Database Execution within context manager
    with db_cursor() as cursor:
        cursor.execute(
            "UPDATE tbl_jobcarddetails SET Status = %s, UpdatedAt = CURRENT_TIMESTAMP WHERE ID = %s",
            (new_status, job_id)
        )
        if cursor.rowcount == 0:
            raise ValueError(f"Job Card #{job_id} not found.")

    return {
        "success": True,
        "job_id": job_id,
        "status": new_status,
        "updated_at": datetime.datetime.now().isoformat(),
    }
```

### Key Principles
- **Explicit Parameters**: Define arguments clearly; avoid `**kwargs` for public RPC contracts unless forwarding.
- **Return Shape & Anvil Serialization Safety**: Return explicit JSON-serializable dictionaries or lists with a consistent structure (`{"success": True, ...}`). **Never return `int` dictionary keys** from `@anvil.server.callable()` functions — Anvil RPC raises `anvil.server.SerializationError` on non-string dict keys; always cast dynamic ID keys with `str(id)` (e.g., `{str(jid): bundle}`). **Never return raw `anvil.users.get_user()` `Row` objects** inside session/context payloads — serialize them to plain dicts (`{"email": user["email"], "role_id": user["role_id"]}`) so the client never triggers `anvil.tables.Row:__anvil_iter_page__` proxy RPCs.
- **No Bare `except:`**: Catch specific exceptions (`ValueError`, `mysql.connector.Error`).
- **Sanitized Logging**: Log errors with context to [logs/service_output.log](file:///d:/BMAAutoAccessories/venv/Lib/site-packages/BMALocal/logs/service_output.log); never log customer passwords or payment tokens.
- **Strict Separation of Test Code**: Test-specific utilities, mock endpoints, and calculations MUST NEVER be added to [server_code/BMALocal.py](file:///d:/BMAAutoAccessories/venv/Lib/site-packages/BMALocal/server_code/BMALocal.py). All unit tests and calculation helpers belong strictly in `tests/` (e.g. `tests/helpers.py`, `tests/unit/`). Production files must remain purely production logic.
- **Bundled Bootstrap Callables, Lightweight Search Indexes & Cursor Sharing**:
  - For forms, startup shells, or views with multiple panels/modals (e.g., `get_user_session_context(role_id, include_bootstrap=True)`, `get_workflow_form_bootstrap`, `get_workflow_forms_batch`, `get_progress_tracker_data(..., include_modals=True)`, `get_jobcard_form_data`, `get_part_edit_details`, `get_reports_bootstrap`, `get_settings_bootstrap`, `get_self_service_bootstrap`), expose a single atomic bootstrap callable (and add its name to the module's `__all__` so [BMALocal.py](file:///d:/BMAAutoAccessories/venv/Lib/site-packages/BMALocal/server_code/BMALocal.py) re-exports it) rather than forcing the client to chain sequential RPCs in `__init__`.
  - Keep cached search indexes ultra-lightweight (e.g., `get_tracker_search_index` selects only the 3 columns `ID, JobCardRef, Fullname` without `GROUP BY` joins across `tbl_invoices` or `tbl_payments`). Never pre-aggregate heavy detail payloads across thousands of historical rows just to populate a search dropdown.
  - Share database work across modules via private `_fetch_*(cursor, ...)` helpers (such as `_fetch_workflow_form_bootstrap_with_cursor`, `_fetch_verify_task_checklist_with_cursor`, and `_fetch_progress_tracker_bundle_with_cursor`) inside **one** `_get_current_user()` gate and **one** `with db_cursor() as cursor:` block. Never have a composite callable invoke 4–6 other `@anvil.server.callable()` wrappers that each re-run `_get_current_user()` and check out separate pool connections, and **never** add auth-skipping parameters to `@anvil.server.callable()` functions.
  - Cache hot reference queries via `cached_lookup(key, loader, ttl_seconds=...)` (`self_service_technicians`, `self_service_parts_taxonomy`, `dashboard_pricing_alert`, `staff_and_technician_names`, `defects_staff_names`, `toolkits`, `tracker_search_index`) and register every cache key under the matching topic in `publish_realtime_event()` inside [server_code/\_common.py](file:///d:/BMAAutoAccessories/venv/Lib/site-packages/BMALocal/server_code/_common.py) so mutations automatically evict server RAM caches and broadcast WebSocket updates.


---

## 2. Authorization & Role Verification

1. **Mandatory Identity Verification**:
   - Every protected function must call `_get_current_user()` or `_require_role(*allowed_roles)` at the very beginning.
   - Client-side permission checks are purely visual; the server is the sole authority.
2. **Role Mapping in MySQL**:
   - Roles are looked up from `tbl_roles` via `role_id` on the logged-in user record.
   - Standard roles: `Admin`, `Manager`, `Technician`, `Staff`, `Cashier`.
   - See [references/auth-and-permissions.md](file:///d:/BMAAutoAccessories/venv/Lib/site-packages/BMALocal/.agents/skills/bmalocal-server-backend/references/auth-and-permissions.md).

---

## 3. Server-Side Validation (True Gate)

Server validation mirrors and enforces all business constraints:
- **Job Cards**: Reject status updates if mandatory inspection points are unverified or technician is unassigned.
- **Invoices**: Enforce line item calculation integrity server-side (`total = sum(qty * price) + vat - discount`). Never trust totals calculated solely on the client.
- **Contacts**: Reject invalid phone formats, duplicate primary contacts, or malformed email addresses.

---

## 4. Unit Test Obligation

- **Every new or updated callable MUST ship with a unit test** in `tests/unit/` created or updated in the same commit.
- A callable is not done without test coverage proving:
  1. Happy path return data.
  2. Rejection of invalid inputs.
  3. Rejection of unauthorized users.
- Register all endpoints and their test status in [references/api-contract.md](file:///d:/BMAAutoAccessories/venv/Lib/site-packages/BMALocal/.agents/skills/bmalocal-server-backend/references/api-contract.md).

---

## 5. Security & Test Gate

Before marking any backend change complete:
1. Verify against the [bmalocal-security](file:///d:/BMAAutoAccessories/venv/Lib/site-packages/BMALocal/.agents/skills/bmalocal-security/SKILL.md) checklist (parameterized queries, role check, no secret leaks).
2. Run pytest to confirm all unit tests pass per [bmalocal-testing-qa](file:///d:/BMAAutoAccessories/venv/Lib/site-packages/BMALocal/.agents/skills/bmalocal-testing-qa/SKILL.md).
3. If fixing a reported bug, verify the regression test was written first and now passes.
