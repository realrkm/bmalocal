# BMALocal Common UI Errors & Solutions

This reference catalogs recurring client-side UI bugs, symptoms, root causes, and verified fix patterns.

---

## 1. Password Visibility Toggle Desynchronization

- **Symptom**: Clicking the eye icon fails to toggle password visibility or resets the input focus.
- **Root Cause**: Anvil re-renders the DOM wrapper on component property updates, detaching event listeners bound by `password_toggle.js`.
- **Fix Pattern**: Use event delegation on a stable parent container or re-initialize `window.initPasswordToggles()` in the form's `form_show` event callback. Ensure no raw password strings are logged or stored.

---

## 2. Horizontal Scroll on Mobile Viewports

- **Symptom**: On screen widths below `600px`, the page exhibits horizontal overflow scrolling.
- **Root Cause**: Hardcoded pixel widths on `ColumnPanel` slots (e.g. `width: 320px`), or data table columns with inflexible min-widths.
- **Fix Pattern**: Set `col_widths: {}` in `form_template.yaml` for small screens, allow text wrapping, or switch to dedicated card repeating panels (like `ProgressTrackerMobileView`).

---

## 3. Double-Click Duplicate Submission

- **Symptom**: Fast double-clicking "Save Job Card" or "Generate Invoice" creates duplicate records in MySQL.
- **Root Cause**: Submit button remained enabled while the first `anvil.server.call()` was awaiting network response.
- **Fix Pattern**:
  ```python
  def btn_save_click(self, **event_args):
      self.btn_save.enabled = False
      try:
          anvil.server.call("save_job_card", self.get_form_data())
      finally:
          self.btn_save.enabled = True
  ```

---

## 4. Canvas Signature Scaling on High-DPI Screens

- **Symptom**: Customer signature looks blurry or coordinates offset from the touch/pen position.
- **Root Cause**: Canvas internal pixel resolution does not match CSS display width/height when `window.devicePixelRatio > 1`.
- **Fix Pattern**: In `signature.js`, multiply canvas width and height by `window.devicePixelRatio` and scale the 2D rendering context accordingly.

---

## 5. Slow or Intermittently Sluggish Modal & Form Loading (`200–1,000 ms` Lag)

- **Symptom**: Clicking a modal button (e.g., `EditJobCard` or Progress Tracker's `JOBCARD`, `DEFECTS`, `QUOTE`, `CONFIRM`, `INVOICE`, `PAYMENT`) freezes briefly before appearing, or opens instantly sometimes and lags on other clicks.
- **Root Causes**:
  1. **Sequential RPCs in `__init__` / `populateForm`**: Firing 3–7 synchronous `anvil.server.call` / `call_s` calls before the form renders.
  2. **Click-Time Skulpt Component Construction**: Calling `FormClass(...)` synchronously inside a click handler when the form contains 35–60 Anvil components (`DatePicker`, `DataGrid` + `RepeatingPanel` row templates, `SignatureForm`, `SearchKeyword`).
  3. **Two-RPC Dropdown Race Window**: Fetching summary data in RPC #1 and modal payloads in a background RPC #2 — clicking a button while RPC #2 is in flight misses cache and queues behind RPC #2.
  4. **Destructive Cache Invalidations**: Clearing `_modals_cache` *before* a background WebSocket refresh returns, invalidating cache on read-only modal closes, or calling `_invalidate_modals_cache()` *after* a child edit form already refreshed the parent tracker.
  5. **Double `alert()` Modal Transitions & GPU Blur Stacking**: Closing one `alert()` and opening a second `alert()`, animating `.modal.fade` over `backdrop-filter: blur(28px)`, nesting `.anvil-role-glass-panel` `backdrop-filter` blurs inside `.modal-content`, flushing `body.modal-open` backgrounds, or using `anvil.BlobMedia` for small signature images (which triggers a lazy `/_/downlink-media/...` HTTP request on render).
  6. **Duplicate Hover/Startup RPC Stampedes & Multi-Job `setTimeout` Saturation**: Binding `pointerenter` + `mousedown` + `touchstart` + `form_show` without a single-flight `_INFLIGHT` guard fires 3–9 identical concurrent RPCs (spawning persistent downlink workers and starving MySQL), while pre-building modal DOM trees for multiple unselected search hits in `0 ms` `setTimeout` loops blocks the main thread (`[Violation] 'setTimeout' handler took <N>ms`).
- **Verified Fix Pattern** (see [ModCache.py](file:///d:/BMAAutoAccessories/venv/Lib/site-packages/BMALocal/client_code/ModCache.py), [ProgressTracker/\_\_init\_\_.py](file:///d:/BMAAutoAccessories/venv/Lib/site-packages/BMALocal/client_code/ProgressTracker/__init__.py), [JobCardForm/\_\_init\_\_.py](file:///d:/BMAAutoAccessories/venv/Lib/site-packages/BMALocal/client_code/JobCardForm/__init__.py), [EditJobCard/\_\_init\_\_.py](file:///d:/BMAAutoAccessories/venv/Lib/site-packages/BMALocal/client_code/EditJobCard/__init__.py)):
  - Bundle parent summary + child modal data into **one single-cursor server RPC** (`include_modals=True`), encoding small images as inline `data:image/png;base64,...` strings, and deduplicate all background pre-warms with `ModCache.warm_cached(...)`.
  - Speculatively warm **JSON data only** for `result[0]`, and pre-warm modal component instances **only for the 1 currently selected entity** in `16 ms` frame-paced `setTimeout` slices (`_prewarm_seq`) **plus** `pointerenter`/`mousedown`/`touchstart` hover listeners on trigger buttons, backed by an 8-item LRU cache.
  - Swap modal-to-modal views **in-place** (`self.clear(); self.add_component(next_form, full_width_row=True)`) and only invalidate caches when `x-close-alert` returns `"updated"`.
  - Keep `.modal-content .anvil-role-glass-panel { backdrop-filter: none !important; }`, `.modal.fade { transition: none !important; }`, and `contain: layout style;` on `.modal-dialog` / `.modal-content`.

---

## 6. Hidden Anvil `Users` Row Proxy RPCs & Python Double-Underscore JS Mangling

- **Symptom**: `Launcher`, `Main`, or `SelfService` triggers unexpected `anvil.tables.Row:__anvil_iter_page__` round-trips during startup, or JS code (`selfservice.js`) cannot find `window.__bmaSelfServiceBootstrap` set from Python.
- **Root Causes**:
  1. Calling `dict(user)`, `user.get(...)`, or `hasattr(user, ...)` on an Anvil `LiveObjectProxy` row returned by `anvil.users.get_user()` forces Anvil to fetch and iterate row keys over RPC.
  2. Writing `anvil.js.window.__bmaSelfServiceBootstrap = ...` inside `class SelfService` triggers Python private name mangling (`_SelfService__bmaSelfServiceBootstrap`).
- **Fix Pattern**:
  - Extract `user["email"]` and `user["role_id"]` directly into a plain Python `dict` (and return plain dicts from `get_user_session_context(role_id, include_bootstrap=True)`).
  - Always use single-underscore JS globals via `setattr(anvil.js.window, "_bmaSelfServiceBootstrap", ...)` and `window._bmaSelfServiceBootstrap`.

---

## 7. Cached Forms Retaining Stale Views/Inputs or Rebuilding Parent Forms Before `alert()`

- **Symptom**: Returning to a previously visited hub (`Contacts`, `Report`, `Workflow`, `ProgressTracker`, `Inventory`, `Revision`, `Settings`, `Booking`) shows the last viewed sub-tab or unsaved draft text; or clicking a `Workflow` card button visibly flashes/reloads `Workflow` before opening the modal (`Quote`, `ConfirmQuote`, `Invoice`, etc.).
- **Root Causes**:
  1. Reusing cached hub/subform instances in `ModNavigation` / `self._subforms` preserves live Anvil widget properties unless explicitly reset on leave.
  2. Calling `get_open_form().btn_Workflow_click()` *before* `alert(content=...)` in `Workflow.ItemTemplate1` destroyed and recreated the active `Workflow` form prior to opening the modal, and calling it unconditionally in `btn_Close_click()` wiped active `Workflow` filters even when cancelling without saving.
- **Fix Pattern**:
  - Implement `reset_view()` on every cached hub and subform (called from `form_hide` and `Main.load_component`) to reset inputs, dropdowns, repeaters, and active sub-tab back to `_first_visible` while keeping RAM data caches (`ModCache`, `_bundle_cache`, `_entity_lru`) warm.
  - Never rebuild the parent `Workflow` form via `btn_Workflow_click()` before `alert()`; instead call `workflow_form.reset_view()` in `0 ms` right after popping the pre-warmed modal (clearing `column_panel_1` and hiding `vehicle_repeater` while keeping `column_panel_2` visible and `_bundle_cache` warm), and refresh snapshot counts via `workflow_form.refresh_after_modal(job_id)` when `x-close-alert` returns `"updated"`.
