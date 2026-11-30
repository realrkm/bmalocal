---
name: bmalocal-performance-reliability
description: >-
  Performance, efficiency, and reliability standards for BMALocal — query and
  call latency budgets, caching, error handling/retries, and monitoring. Use
  for any change touching database queries, server callables, page load, or
  the realtime connection, and whenever a change could affect app speed or
  uptime.
---

# BMALocal Performance, Efficiency & Reliability Standards

This skill governs latency budgets, database query efficiency, fault resilience, transaction integrity, and proactive log monitoring for BMALocal.

---

## 1. Standing Monitoring Pass (ADLC Continuous Feedback)

> **At the start of any work session touching BMALocal, or upon explicit request:**
> 1. Review [logs/service_output.log](file:///d:/BMAAutoAccessories/venv/Lib/site-packages/BMALocal/logs/service_output.log) and [logs/chat_ws_server.log](file:///d:/BMAAutoAccessories/venv/Lib/site-packages/BMALocal/logs/chat_ws_server.log) for recurring error patterns, unhandled exceptions, port collisions, or connection timeouts.
> 2. Check for MySQL slow query warnings or aborted connection spikes.
> 3. Log any newly discovered defect patterns in the appropriate skill's `common-*-errors.md` and write a reproducing test before fixing.

---

## 2. Latency Budgets & Target Benchmarks

Keep operations strictly within these latency limits on standard workshop hardware:

| User Operation | Max Acceptable Latency | Implementation Pattern |
| :--- | :--- | :--- |
| **Post-Login Shell (`Launcher` -> `Main` / `SelfService`)** | `< 50 ms` warm (`0` blocking RPCs) / `1` silent RPC cold | `sessionStorage` stale-while-revalidate + `get_user_session_context(role_id, include_bootstrap=True)` + plain dict user |
| **Modal / Subform Open (Cached / Pre-warmed)** | `< 16 ms` (`0` click RPCs) | Atomic single-RPC bundle (`get_workflow_forms_batch`, `include_modals=True`) + hover/idle pre-warmed form instances + in-place swap |
| **Hub / Section / Recent Entity Switch** | `< 50 ms` | Cached hubs (`ModNavigation.prewarm_*`) with `reset_view()` on leave, `_subforms` cache, bounded LRU, `_load_seq` guard |
| **Instant Search (Contacts / Reg / Part)** | `< 300 ms` | Indexed `LIKE 'prefix%'` or exact index lookups; speculative warm of `result[0]` |
| **Job Card List Load** | `< 1000 ms` | Server-side pagination (`LIMIT %s OFFSET %s`); select specific columns, never `SELECT *` |
| **Job Card Save / Status Transition** | `< 500 ms` | Single atomic transaction in `db_cursor()`, non-blocking `publish_realtime_event()` |
| **Invoice Save & Calculation** | `< 500 ms` | Batch insertion of line items; calculate totals in memory before committing |
| **PDF Generation (wkhtmltopdf)** | `< 2500 ms` | Lazy-load `pdfkit` via `get_pdfkit()`; disable trigger button with `finally:` re-enable |

---

## 3. Database Query Efficiency

- **Index Enforcement**: Every query filtering or sorting on `ChassisNo`, `RegistrationNo`, `ClientContactID`, `Status`, or `CreatedAt` must be backed by an index in [references/schema.md](file:///d:/BMAAutoAccessories/venv/Lib/site-packages/BMALocal/.agents/skills/bmalocal-database-ops/references/schema.md).
- **No N+1 Queries**: Never execute a database query inside a Python loop.
  - **Forbidden**: Looping over 50 job cards and executing `SELECT * FROM tbl_assignedcarparts WHERE JobCardID = %s` for each.
  - **Mandatory**: Use a `JOIN` or fetch all related parts with `WHERE JobCardID IN (%s, %s, ...)` and assemble in memory.
- **Strict Column Selection**: Never use `SELECT *` on high-volume tables (`tbl_jobcarddetails`, `tbl_invoices`, `tbl_stockparts`). Request only the specific columns needed by the calling UI.
- **Unbounded Lists Must Be Paginated**: All tables, repeating panels, and reports that can exceed 50 items must implement pagination.

---

## 4. Connection Pooling & Resource Cleanup

- Always use the `db_cursor()` context manager from [server_code/\_common.py](file:///d:/BMAAutoAccessories/venv/Lib/site-packages/BMALocal/server_code/_common.py#L152-L165).
- The context manager guarantees:
  1. Connection is retrieved from the lazy per-worker `_get_db_pool()` (`pool_size` default `2`, capped at `<= 4` per `anvil_downlink_worker` process).
  2. Transaction commits automatically on success.
  3. Transaction rolls back automatically on error.
  4. Both cursor and connection are safely returned to the pool in the `finally:` block.
- **Persistent Multi-Worker Pool Cap**: Because `DOWNLINK_CAN_PERSIST="true"` keeps spawned `anvil_downlink_worker` OS processes alive, never eagerly create `_db_pool` at module import time and never raise per-worker `pool_size` above `4` (prevents `DatabaseError: 1040: Too many connections` across concurrent workers).

---

## 5. Resilience & Fault Tolerance

1. **Client-Side Server Call Wrappers**:
   - Wrap client-side calls in `try...except` handling `anvil.server.AppOfflineError`:
     ```python
     try:
         result = anvil.server.call("update_job_status", job_id, status)
     except anvil.server.AppOfflineError:
         anvil.Notification("Local server is unreachable. Check network.", style="danger").show()
     except Exception as e:
         anvil.Notification(f"Error: {e}", style="warning").show()
     ```
2. **WebSocket Reconnect with Exponential Backoff**:
   - The Walkie-Talkie client in [walkietalkie.js](file:///d:/BMAAutoAccessories/venv/Lib/site-packages/BMALocal/theme/assets/walkietalkie.js) must reconnect with backoff (`1s`, `2s`, `4s`, max `10s`) upon unexpected disconnects, rather than flooding the port or halting silently.
3. **Atomic Operations**: Multi-table updates (e.g. closing a Job Card and generating an Invoice) must run inside a single transaction so that partial failures rollback completely.

---

## 6. Instant Form & Modal Loading Playbook (Server + Client)

Use this checklist whenever optimizing slow or intermittently sluggish forms/modals (reference implementation: [job_cards.py](file:///d:/BMAAutoAccessories/venv/Lib/site-packages/BMALocal/server_code/job_cards.py), [Launcher/\_\_init\_\_.py](file:///d:/BMAAutoAccessories/venv/Lib/site-packages/BMALocal/client_code/Launcher/__init__.py), [Workflow/\_\_init\_\_.py](file:///d:/BMAAutoAccessories/venv/Lib/site-packages/BMALocal/client_code/Workflow/__init__.py), [ProgressTracker/\_\_init\_\_.py](file:///d:/BMAAutoAccessories/venv/Lib/site-packages/BMALocal/client_code/ProgressTracker/__init__.py), [JobCardForm/\_\_init\_\_.py](file:///d:/BMAAutoAccessories/venv/Lib/site-packages/BMALocal/client_code/JobCardForm/__init__.py), [EditJobCard/\_\_init\_\_.py](file:///d:/BMAAutoAccessories/venv/Lib/site-packages/BMALocal/client_code/EditJobCard/__init__.py)):

1. **Single-RPC, Single-Cursor Atomic Bootstrap**:
   - Collapse multi-call form initializations (e.g., 5–9 sequential RPCs across `Workflow` modals, 7 RPCs in `EditJobCard`, or startup routing + permissions + bootstrap in `Launcher`) into **1 atomic server callable** (`get_workflow_form_bootstrap`, `get_workflow_forms_batch`, `get_user_session_context(..., include_bootstrap=True)`, `get_progress_tracker_data(..., include_modals=True)`) executing under **1 `_get_current_user()` check and 1 `with db_cursor() as cursor:` checkout**.
   - Never iterate Anvil `LiveObjectProxy` `Users` rows (`dict(user)`, `user.get(...)`, `hasattr(user, ...)`), which trigger synchronous `__anvil_iter_page__` RPCs; extract `user["email"]` and `user["role_id"]` directly into a plain dict.
   - Extract private `_fetch_*(cursor, ...)` helpers (never decorated with `@anvil.server.callable()`) so composite endpoints reuse the same cursor instead of calling other `@anvil.server.callable()` functions that re-authenticate and check out extra pool connections.
   - Include foreign-key IDs directly in `LEFT JOIN` read payloads (e.g., `CarPartID` in `getQuotationConfirmationFeedback`) to eliminate N+1 lookup RPC loops during save (`Invoice.btn_Save_click`), and use `get_part_edit_details` + speculative `result[0]` warming instead of 3-RPC part selection chains.
   - Replace correlated subqueries with flat `LEFT JOIN`s and compute totals/statuses in Python from already-fetched rows rather than running duplicate `SUM(...)` queries.
   - Encode small binary images (e.g., staff/customer signatures) as inline `data:image/png;base64,...` strings instead of `anvil.BlobMedia` so rendering does not trigger extra `/_/downlink-media/...` HTTP requests.

2. **Eliminate Click-Time Skulpt Construction & Duplicate RPC Stampedes**:
   - **Single-Flight Background Warmers (`ModCache.warm_cached` / `is_inflight`)**: Because `pointerenter`, `mousedown`, `touchstart`, and `form_show` all fire within `80 ms` while Skulpt suspends an in-flight RPC, every hover/startup pre-warm MUST use `ModCache.warm_cached(...)` or an `_inflight` set so 1 user action never triggers 3–9 parallel duplicate RPCs (and avoid firing non-essential lookup RPCs on `Main` login timers).
   - **Speculative Data-Only Search Warm**: After search results populate a selector dropdown, silently hydrate **JSON data only** (`get_progress_tracker_data(first_id, True)`) for `result[0]` in `setTimeout(..., 0)` — **never** pre-construct detached `FormClass(...)` DOM trees for unselected search hits.
   - **Frame-Paced Selected-Only Form Pre-Warm**: Once bundle data is active for the **1 currently selected entity**, pre-instantiate form components in `16 ms` (`setTimeout(..., 16)`) frame-paced slices guarded by a monotonic `_prewarm_seq` counter (starting with the active workflow stage's modal) so Chrome never logs `[Violation] 'setTimeout' handler took <N>ms`. Defer second-level child pre-warms (e.g., `EditJobCard` inside `JobCardForm`) until the first modal's `show` event.
   - **Hover / Pointer-Down Pre-Warm**: Bind passive `pointerenter`, `mousedown`, and `touchstart` handlers on action buttons to immediately build that button's target form before `click` fires.
   - **In-Place Modal Swap**: Swap modal-to-modal transitions inside the existing open modal (`self.clear(); self.add_component(..., full_width_row=True)`) instead of closing and re-opening `alert()`.

3. **Zero Cache-Miss Windows (LRU + Non-Destructive Refresh)**:
   - Keep a bounded client LRU cache (e.g., 8 recent entities) evicted per `entity_id` on `window.bmaRealtime` events.
   - Never clear `_modals_cache` or `_prewarmed_modals` *before* an in-flight background refresh for the same entity returns; swap atomically when the response arrives.
   - Only invalidate caches when a modal closes with `value="updated"` (read-only/cancelled closes return `False` and immediately re-prewarm that single modal without rebuilding the parent screen).
   - Separate **transient UI state** from **RAM data caches**: reset widget inputs/selections/tabs cleanly on navigation via `reset_view()` while preserving `ModCache`, `_bundle_cache`, `_entity_lru`, and `_subforms` in RAM.
   - Use server `cached_lookup()` + client `ModCache` (`ModGetData`) for reference lists (`self_service_technicians`, `self_service_parts_taxonomy`, `dashboard_pricing_alert`, `staff_and_technician_names`, `defects_staff_names`, `toolkits`, `tracker_search_index`), invalidated on mutations via `invalidate_lookup_cache()` + `publish_realtime_event()`.

4. **GPU Paint & Persistent Worker Rules**:
   - Avoid nested `backdrop-filter` blurs inside `.modal-content`, keep `.modal.fade` transitions disabled, avoid `body.modal-open` background flushes, and apply `contain: layout style;` to `.modal-dialog` / `.modal-content`.
   - Because `start-local.ps1` sets `DOWNLINK_CAN_PERSIST="true"`, always remind the user to **restart `anvil-app-server`** and **hard-refresh the browser (`Ctrl + Shift + R`)** to activate server-worker and CSS/client bundle optimizations.
