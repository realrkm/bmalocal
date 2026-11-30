# BMALocal Component Catalog & Form Inventory

This document inventories the key forms, custom components, and navigation structures across BMALocal's 105+ client modules.

---

## 1. Core Workflow Forms

| Module / Form | Purpose | Key Components | Backing Server Callables |
| :--- | :--- | :--- | :--- |
| **`Launcher` / `SelfService`** | Post-login router & Technician Self-Service portal | Custom HTML + `theme/assets/selfservice.js` | `get_user_session_context(..., include_bootstrap=True)`, `get_self_service_bootstrap`, `saveOrUpdateTechnicianPortalDefectsAndRequestedParts` |
| **`Main`** | Application shell, navigation drawer, notification bell, Walkie-Talkie | `ColumnPanel`, sidebar `Button`s (hover prewarm), `WalkieTalkieChat` | `get_user_session_context`, `get_notifications_and_alerts`, `ModNavigation.prewarm_*` |
| **`JobCard` / `JobCardForm` / `EditJobCard`** | Vehicle intake, symptom recording, inspection checklists, in-place modal editing | `TextBox` (VIN, Plate), `DropDown` (Tech, Staff), `SignatureForm` | `get_jobcard_form_data`, `save_job_card_details`, `update_job_card_details` |
| **`Workflow` + Stage Modals** (`TechnicianDefectsAndRequestedParts`, `Quote`, `DuplicateEntries`, `ConfirmQuote`, `InServiceForm`, `VerifyTask`, `Invoice`) | Repair pipeline dashboard, 3-up card grid (`ItemTemplate1`), zero-click-RPC stage modals | `DropDown` (Status, RegNo), `RepeatingPanel` (`ItemTemplate1`), `DataGrid` (assigned parts), `SignatureForm` | `get_all_jobcards_by_status`, `getTechnicianJobCards`, `get_workflow_form_bootstrap`, `get_workflow_forms_batch`, `get_part_edit_details`, `saveInvoice`, `saveConfirmationDetails` |
| **`Contacts` / `Client` / `Tehnicians` / `Staffs`** | Customer, technician, staff, and toolkit directory | `SearchKeyword`, `RepeatingPanel`, `Button` (Add/Edit) | `getClientReport`, `getTechnicianReport`, `getStaffReport`, `get_toolkits` |
| **`Booking`** | Workshop appointment scheduling & reminders | `SearchKeyword`, `DatePicker`, `DataGrid` (`RowTemplate24`) | `getBookingDetails`, `saveBookingDetails`, `updateAppointmentSent` |
| **`ProgressTracker` / `ProgressTrackerMobileView`** | Real-time vehicle repair milestone display & instant artifact modals | Step progress indicator, 3-column RAM search, 8-item LRU cache | `get_tracker_search_index`, `search_tracker_jobcards`, `get_progress_tracker_data(..., include_modals=True)`, `get_progress_tracker_modals_batch` |
| **`Inventory` / `Revision` / `Settings` / `Report`** | Stock & pricing management, quote/invoice revisions, RBAC settings, analytics reports | Cached subform tabs (`_subforms`) with `reset_view()` on leave | `getLocationAndSupplier`, `get_part_edit_details`, `get_settings_bootstrap`, `get_reports_bootstrap` |

---

## 2. Specialized Components

- **`SignatureComponent` / `SignatureForm`**:
  - Implements HTML5 canvas signature capture via [theme/assets/signature.js](file:///d:/BMAAutoAccessories/venv/Lib/site-packages/BMALocal/theme/assets/signature.js).
  - Encodes signature to Base64 PNG data URL before sending to server for PDF embedding.
- **`WalkieTalkieChat`**:
  - Integrates with the WebSocket chat daemon on port 8765 via [theme/assets/walkietalkie.js](file:///d:/BMAAutoAccessories/venv/Lib/site-packages/BMALocal/theme/assets/walkietalkie.js).
  - Handles push-to-talk audio streaming, text messaging, and read receipts.
- **`BarcodeVideoFrame`**:
  - WebRTC camera video feed capturing 1D/2D barcodes using [theme/assets/barcode.js](file:///d:/BMAAutoAccessories/venv/Lib/site-packages/BMALocal/theme/assets/barcode.js).
