# BMALocal Unit Test Conventions & Harness Guide

This document outlines how unit tests are organized, mocked, and executed for BMALocal's server functions and business calculations.

---

## 1. Test Directory Structure
> **STRICT ISOLATION**: All unit tests, test fixtures, calculation helpers, and E2E browser tests must be placed inside the `tests/` folder. Production code (`server_code/BMALocal.py`) must never contain test functions or temporary test endpoints.

```text
tests/
├── conftest.py                                # Shared pytest fixtures (mock Anvil user, ModCache/client_code cleanup, browser args)
├── helpers.py                                 # Test helper functions, calculation utilities, and stubs
├── unit/                                      # Unit test suites (pytest)
│   ├── test_auth.py                           # Session and role authorization checks
│   ├── test_jobcards.py                       # JobCard status machines & validations
│   ├── test_invoices.py                       # Invoice tax, line item, and total math
│   ├── test_walkietalkie.py                   # Message formatting and chat helpers
│   ├── test_contacts.py                       # Client & technician record validations
│   ├── test_phase1_startup_performance.py     # Lazy optional server imports & startup checks
│   ├── test_phase2_realtime_and_cache.py      # ModCache TTL/topic invalidation & realtime event publishing
│   ├── test_reports_speed.py                  # Reports hub, sub-hubs, and get_reports_bootstrap speed
│   ├── test_contacts_speed.py                 # Contacts hub, subforms, and cached toolkits speed
│   ├── test_booking_speed.py                  # Booking sargable SQL, cache, and speculative reg pre-warm
│   ├── test_progress_tracker_modal_speed.py   # Lazy DB pool cap, ModCache single-flight, tracker search & atomic modals
│   ├── test_launcher_speed.py                 # Launcher/Main/SelfService session bootstrap, plain user dict, server caches
│   ├── test_navigation_clean_reset.py         # Clean reset_view() on leave while preserving RAM caches & subform instances
│   └── test_workflow_forms_speed.py           # Workflow batch prefetch, hover modal prewarm & 0-RPC hydration of all 7 modals
├── integration/                               # Integration tests against test schema
│   └── test_db_queries.py                     # Query tests against isolated test schema
└── e2e/                                       # End-to-End browser tests (Playwright)
    └── test_auth_flow.py                      # Authentication, viewport rendering & regression flows
```

### Namespace & Module Stubbing Hygiene (Hard Rule)
- Always stub `anvil.*` and `client_code.*` modules inside individual test functions using `monkeypatch.setitem(sys.modules, ...)` — **never** assign `sys.modules[...] = ...` at module top-level during pytest collection, as top-level overrides pollute subsequent unit test files.
- When importing a nested Anvil form subpackage (such as `client_code.Workflow.ItemTemplate1`), remember Python imports the parent package (`client_code.Workflow`) first — always stub the parent package's `_anvil_designer` (`client_code.Workflow._anvil_designer`) alongside the child's `_anvil_designer` in `monkeypatch.setitem(sys.modules, ...)`.
- [tests/conftest.py](file:///d:/BMAAutoAccessories/venv/Lib/site-packages/BMALocal/tests/conftest.py) automatically clears `ModCache` and strips dynamically bound non-dunder attributes from the `client_code` namespace package after each unit test so stubbed `client_code.ModGetData` attributes never leak across tests.

---

## 2. Mocking Anvil Runtime & Database Pool

Because BMALocal runs inside Anvil's server environment, tests executed outside Anvil (e.g. via `pytest`) mock the Anvil environment modules:

```python
# tests/conftest.py
import pytest
from unittest.mock import MagicMock, patch

@pytest.fixture(autouse=True)
def mock_anvil_environment():
    """Mock anvil.users and database connection pool for pure unit tests."""
    with patch("anvil.users.get_user") as mock_get_user, \
         patch("server_code.BMALocal.get_db_connection") as mock_db_conn:
        mock_get_user.return_value = {
            "email": "admin@bmaauto.com",
            "role_id": 1,
            "role_name": "Admin"
        }
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_conn.cursor.return_value = mock_cursor
        mock_db_conn.return_value = mock_conn
        yield {
            "get_user": mock_get_user,
            "cursor": mock_cursor,
            "conn": mock_conn,
        }
```

---

## 3. Standard Test Pattern for Callables

Every test suite must cover three fundamental branches:

```python
# Example: test_jobcards.py
import pytest
from server_code.BMALocal import update_job_card_status

def test_update_status_happy_path(mock_anvil_environment):
    """Admin updating valid status succeeds."""
    mock_cursor = mock_anvil_environment["cursor"]
    mock_cursor.rowcount = 1
    
    result = update_job_card_status(job_id=101, new_status="In-Service")
    assert result.get("success") is True

def test_update_status_unauthorized_role(mock_anvil_environment):
    """User without proper role is rejected."""
    mock_anvil_environment["get_user"].return_value = {
        "email": "guest@bmaauto.com",
        "role_id": 99,
        "role_name": "Guest"
    }
    with pytest.raises(Exception, match="permission"):
        update_job_card_status(job_id=101, new_status="In-Service")

def test_update_status_invalid_transition():
    """Transitioning to an invalid status raises a ValueError."""
    with pytest.raises(ValueError):
        update_job_card_status(job_id=101, new_status="NON_EXISTENT_STATUS")
```

---

## 4. Regression Test Catalog

When fixing a bug, register the regression test below:

| Bug ID / Summary | Offending File | Test Name | Guarded Scenario |
| :--- | :--- | :--- | :--- |
| **BUG-001**: Password toggle plain text leak | `theme/assets/password_toggle.js` | `test_password_toggle_no_logging` | Ensures DOM toggle never prints or dispatches password value |
| **BUG-002**: JobCard transition to In-Service missing technician | `server_code/BMALocal.py` | `test_jobcard_in_service_requires_tech` | Rejects transition if technician ID is null |
| **BUG-003**: Inspection button re-enabled before notification expires | `client_code/ProgressTracker/__init__.py` | `test_inspection_button_stays_disabled_until_notification_timeout` | Keeps the inspection button disabled for the notification's 3-second timeout |
| **BUG-004**: Inspection checklist accepts blank required fields | `client_code/VehicleInspectionChecklist/__init__.py` | `test_update_rejects_blank_checklist_components` | Rejects unchecked items, blank enabled textboxes and dates, and missing photos with notifications |
| **BUG-005**: Saved inspection checklist is not restored when reopened | `client_code/VehicleInspectionChecklist/__init__.py` | `test_load_existing_inspection_data_populates_form_and_retains_photos` | Restores saved checkbox states, field values, dates/times, and photo previews; prevents saving if loading failed |
| **BUG-006**: Self-service inspection checklist has no required photo upload | `theme/assets/selfservice.js`, `client_code/SelfService/__init__.py` | `test_saving_selfservice_checklist_rejects_missing_photos` | Blocks checklist saving without three uploads; validates media conversion and forwards photo uploads for persistence |
| **BUG-007**: Final Quality & Handover is not restored across checklist formats | `server_code/BMALocal.py`, `client_code/VerifyTask/__init__.py`, `theme/assets/selfservice.js` | `test_get_vehicle_inspection_data_loads_verify_task_section_f_row` | Loads legacy and shared Section F records, preserves current checkbox keys and fields, and hydrates self-service checklist data without overwriting local drafts |
| **BUG-008**: Technician Portal service history search strips spaces from registration in empty/loading messages | `theme/assets/selfservice.js` | `test_selfservice_js_preserves_entered_spacing_in_no_matches_message` | Preserves trimmed uppercase spacing entered by the user in Technician Portal loading and empty-state messages while retaining normalized SQL matching |
| **BUG-009**: Anvil RPC `SerializationError` on `int` dict keys in batch modal callables | `server_code/job_cards.py` | `test_tracker_search_index_and_batch_modals_happy_invalid_unauth_and_invalidation` | Ensures batch modal dictionary keys are always `str(job_id)` rather than raw `int` keys |
| **BUG-010**: MySQL `1040: Too many connections`, 9x duplicate `get_tracker_search_index` stampede, and slow ProgressTracker modals | `server_code/_common.py`, `server_code/job_cards.py`, `client_code/ModCache.py`, `client_code/ProgressTracker/__init__.py` | `test_db_pool_is_lazy_and_capped_for_persistent_downlink_workers`, `test_mod_cache_warm_cached_deduplicates_concurrent_inflight_rpcs`, `test_progress_tracker_search_and_dropdown_change_execute_with_zero_blocking_rpcs` | Enforces lazy `<= 4` per-worker DB pool, single-flight `ModCache.warm_cached` deduplication, lightweight 3-column search index, data-only `result[0]` warm, and atomic `include_modals=True` hydration |
| **BUG-011**: `Launcher`/`Main`/`SelfService` slow startup from `LiveObjectProxy` row iteration RPCs & Python `__` name mangling on `window._bmaSelfServiceBootstrap` | `server_code/users.py`, `client_code/Launcher/__init__.py`, `client_code/SelfService/__init__.py`, `theme/assets/selfservice.js` | `test_get_user_session_context_plain_dict_and_bundled_bootstrap`, `test_selfservice_consumes_preloaded_bootstrap_and_js_uses_combined_bootstrap` | Verifies plain-dict user serialization (`0` `__anvil_iter_page__` RPCs), single-underscore JS window bootstrap handoff, and cached technician/parts/pricing-alert lookups |
| **BUG-012**: Cached hubs and subforms retaining dirty inputs or last-selected sub-tab across navigation | `client_code/Main/__init__.py`, `client_code/Contacts/__init__.py`, `client_code/Report/__init__.py`, `client_code/ProgressTracker/__init__.py`, `client_code/Workflow/__init__.py` | `test_contacts_hub_resets_dirty_subform_and_returns_to_default_tab_on_leave`, `test_report_hub_resets_selection_search_bar_and_nested_subforms_on_leave`, `test_workflow_status_change_batches_prefetch_and_resets_cleanly_on_hide` | Verifies `reset_view()` clears transient UI inputs/tabs on `form_hide` and `Main.load_component` while preserving RAM data caches and pre-constructed subforms |
| **BUG-013**: Workflow 5–9 RPC modal waterfall, pre-open `Workflow` rebuild, `ConfirmQuote` string-amount `ValueError`, and `Invoice` N+1 `CarPartID` save + `Notofication` typo | `server_code/job_cards.py`, `server_code/quotations.py`, `client_code/Workflow/ItemTemplate1/__init__.py`, `client_code/ConfirmQuote/__init__.py`, `client_code/Invoice/__init__.py` | `test_get_workflow_form_bootstrap_and_batch_happy_invalid_and_unauth`, `test_all_7_workflow_forms_hydrate_with_zero_rpcs_when_preloaded`, `test_workflow_item_template_hover_prewarms_and_opens_modals_with_zero_click_rpcs` | Verifies single-cursor `get_workflow_form_bootstrap`/`get_workflow_forms_batch`, `0`-RPC modal hydration across all 7 forms, string-amount float coercion in `ConfirmQuote`, and preloaded `CarPartID` reuse in `Invoice` |
