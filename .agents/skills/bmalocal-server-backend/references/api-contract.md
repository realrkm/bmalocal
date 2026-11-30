# BMALocal Server API Contract & Endpoint Register

This register documents key `@anvil.server.callable` endpoints, their input/output contracts, required roles, calling forms, and test coverage status.

---

## 1. Core Endpoints Register

| Callable Function | Input Parameters | Output Shape | Required Roles | Called From (Form) | Unit Test | E2E Path |
| :--- | :--- | :--- | :--- | :--- | :---: | :---: |
| `get_faq_html` | `None` | `str` (HTML) | Any Authenticated | `FAQ` | [x] | [ ] |
| `get_chat_user_profile` | `None` | `dict` (email, role_name, initials) | Any Authenticated | `WalkieTalkieChat` | [x] | [x] |
| `get_chat_history` | `limit: int = 50` | `list[dict]` (messages) | Any Authenticated | `WalkieTalkieChat` | [x] | [x] |
| `save_job_card` | `data: dict` | `dict` (success, job_id) | `Admin`, `Manager`, `Staff` | `JobCardForm` | [x] | [x] |
| `update_job_status` | `job_id: int, status: str` | `dict` (success, status) | `Admin`, `Manager`, `Technician` | `JobCard`, `Workflow` | [x] | [x] |
| `get_jobcard_details` | `job_id: int` | `dict` (full vehicle & tasks) | Any Authenticated | `JobCard`, `TechnicianJobCardDetails` | [x] | [x] |
| `generate_invoice` | `invoice_data: dict` | `dict` (success, invoice_id) | `Admin`, `Manager`, `Cashier` | `InvoiceForm` | [x] | [x] |
| `download_invoice_pdf` | `invoice_id: int` | `anvil.Media` (PDF binary) | `Admin`, `Manager`, `Cashier` | `Invoice` | [x] | [x] |
| `search_contacts` | `keyword: str` | `list[dict]` (contacts) | Any Authenticated | `Contacts`, `Client` | [x] | [x] |
| `save_client_contact` | `contact_dict: dict` | `dict` (success, contact_id) | `Admin`, `Manager`, `Staff` | `EditClient` | [x] | [x] |
| `get_vehicle_inspection_data` | `jobcard_id: int` | `dict` (checkboxes, textboxes, dates, images); normalizes both `V-*` checklist rows and SelfService `A1`-`E4` rows into `VehicleInspectionChecklist` component keys; populates `dates.date_picker_time_start` from the latest matching checklist `UpdatedAt`; returns initialized empty values without loading detail rows when neither inspection table has a matching `JobCardRefID` | Any Authenticated | `VehicleInspectionChecklist`, `SelfService` | [x] | [x] |
| `getVerifyTaskChecklist` | `jobCardId: int` | Saved Final Quality & Handover fields plus `time_start` from the latest matching `tbl_technicianinspectionchecklist.UpdatedAt`; returns `time_start` even if an F1 checklist entry has not been saved | Any Authenticated | `VerifyTask` | [x] | [x] |
| `save_update_vehicle_inspection` | `jobcard_id: int, data_dict: dict` (checkboxes, textboxes, ISO dates/datetimes, images, labels) | `dict` (success, jobcard_id) | `Administrator`, `Admin`, `Manager`, `Technician` | `VehicleInspectionChecklist` | [x] | [ ] |
| `saveOrUpdateTechnicianPortalDefectsAndRequestedParts` | `jobcardID, tech_notes, defects, requiredparts, staff, signature, checklist=None, inspection_images=None` | `bool`; checklist saves require and upsert `image_1`, `image_2`, and `image_3` in `tbl_vehicleinspectionimages` | Any Authenticated | `SelfService` | [x] | [ ] |
| `delete_payment` | `payment_id: int` | `dict` (success, payment_id, jobcard_id) | `Admin` | `PaymentForm.RowTemplate3` | [x] | [ ] |
| `calculate_invoice_breakdown` | `subtotal: float, discount_percent: float = 0.0, tax_rate_percent: float = 16.0` | `dict` (subtotal, discount_amount, net_subtotal, tax_amount, total_amount) | Any Authenticated | `InvoiceForm`, `QuoteForm` | [x] | [ ] |
| `get_settings_bootstrap` | `None` | `dict` (roles, roles_list, roles_html, users) | Any Authenticated | `ModGetData`, `Settings` | [x] | [ ] |
| `get_reports_bootstrap` | `sections: list[str] \| None = None` | `dict` (clients, car_details, technicians_report, assigned_jobcards, staffs_report, price_catalogue, stock_location, stock_balance, quote_invoice_totals, payment_summary) | Any Authenticated | `ModGetData`, `Report` | [x] | [ ] |
| `get_assigned_jobcards_bootstrap` | `None` | `dict` (technicians, jobcards_by_status) | Any Authenticated | `ModGetData`, `AssignedJobcards` | [x] | [ ] |
| `get_periodic_invoices_with_summary` | `start_date, end_date, jobcard_id: int` | `dict` (invoices, summary) | Any Authenticated | `MonthlyPerformanceSchedule` | [x] | [ ] |
| `save_monthly_schedule_batch` | `jobcard_id: int, fullname: str, invoice_total, total_paid, total_discount, balance, rows: list[dict]` | `dict` (success, saved_count) | Any Authenticated | `MonthlyPerformanceSchedule` | [x] | [ ] |
| `get_toolkits` | `value: int \| None = None` | `list[dict]` (ID, ToolkitName, Cost) | Any Authenticated | `Tehnicians`, `EditTechnician`, `EditToolkit`, `ModGetData` | [x] | [ ] |
| `save_toolkit_data` | `name: str, amount: float` | `None` (invalidates cache + publishes `contacts` event) | Any Authenticated | `Toolkits` | [x] | [ ] |
| `update_toolkit_data` | `name: str, amount: float, toolkit_id: int` | `None` (invalidates cache + publishes `contacts` event) | Any Authenticated | `EditToolkit` | [x] | [ ] |
| `getBookingDetails` | `None` | `list[dict]` (No, ID, Fullname, Phone, RegNo, Period, FormattedSchedule, Details) | Any Authenticated | `Booking`, `ModGetData` | [x] | [ ] |
| `saveBookingDetails` | `customer_id: int, regno: str, period, details: str` | `bool` (invalidates cache + publishes `bookings` event) | Any Authenticated | `Booking` | [x] | [ ] |
| `updateAppointmentSent` | `booking_id: int` | `None` (invalidates cache + publishes `bookings` event) | Any Authenticated | `Booking.RowTemplate24` | [x] | [ ] |
| `get_jobcard_form_data` | `job_id: int` | `dict \| None` (full job card, client, checked-in staff, assigned technician, cleaned `WorkDone`) | Any Authenticated | `JobCardForm`, `EditJobCard`, `ProgressTracker` | [x] | [ ] |
| `get_defects_form_init_data` | `job_id: int` | `dict` (defects_list with inline base64 `Signature`, fallback, cached `staff_names`) | Any Authenticated | `DefectsForm`, `ProgressTracker` | [x] | [ ] |
| `get_progress_tracker_data` | `job_id: int, include_modals: bool = False` | `dict \| None` (job_card, client, invoice_status, invoice_total, previous_payment, cancelled_reason, plus `modals` when `include_modals=True`) | Any Authenticated | `ProgressTracker`, `ProgressTrackerMobileView` | [x] | [ ] |
| `get_progress_tracker_modals_bundle` | `job_id: int` | `dict` (jobcard, defects, quote, confirm, invoice, payment) | Any Authenticated | `ProgressTracker`, `ProgressTrackerMobileView` | [x] | [ ] |
| `get_tracker_search_index` | `None` | `list[dict]` (lightweight 3-column index: `id`, `label`, `ref_low`, `name_low`) | Any Authenticated | `ModGetData`, `ProgressTracker`, `ProgressTrackerMobileView` | [x] | [ ] |
| `search_tracker_jobcards` | `search_value: str` | `dict` (`items`, `index`, `top_bundle`) | Any Authenticated | `ProgressTracker`, `ProgressTrackerMobileView` | [x] | [ ] |
| `get_progress_tracker_modals_batch` | `job_ids: list[int]` (up to 5) | `dict[str, dict]` (string-keyed modal bundles for Anvil RPC serialization safety) | Any Authenticated | `ProgressTracker`, `ProgressTrackerMobileView` | [x] | [ ] |
| `get_user_session_context` | `role_id: int \| None = None, include_bootstrap: bool = False` | `dict \| None` (`user` plain dict `{"email", "role_id"}`, `role_name`, `permissions`, plus `self_service_bootstrap` for Technician or `initial_notifications` for Main when `include_bootstrap=True`) | Any Authenticated | `Launcher`, `Main` | [x] | [ ] |
| `get_self_service_bootstrap` | `None` | `dict` (`technicians` cached 300s, `parts` taxonomy cached 300s) | Any Authenticated | `SelfService`, `selfservice.js`, `Launcher` | [x] | [ ] |
| `getStaffAndTechnicianNames` | `None` | `list[tuple[str, str]]` (cached 300s under `staff_and_technician_names`, invalidated on `contacts`) | Any Authenticated | `TechnicianDefectsAndRequestedParts` | [x] | [ ] |
| `getQuotationConfirmationFeedback` | `JobCardID: int` | `list[dict]` (`Name`, `Number`, `Quantity`, `Amount`, `CarPartID`) | Any Authenticated | `ConfirmQuote`, `Invoice` | [x] | [ ] |
| `get_workflow_form_bootstrap` | `job_id: int, action_key: str` (`TECHNICIAN REVIEW` \| `CREATE QUOTE` \| `CONFIRM QUOTE` \| `IN SERVICE` \| `VERIFY TASK` \| `ISSUE INVOICE`) | `dict \| None` (single-cursor stage bundle: `job_ref_items`, `instructions`, `tech_notes`, plus stage-specific `staff_items`, `duplicate_count`/`duplicate_entries`, `defects`/`priced_defects`/`requested_parts`, `assigned_parts`, `feedback_items`, or `checklist`) | Any Authenticated | `Workflow.ItemTemplate1`, `TechnicianDefectsAndRequestedParts`, `Quote`, `ConfirmQuote`, `InServiceForm`, `VerifyTask`, `Invoice` | [x] | [ ] |
| `get_workflow_forms_batch` | `specs: list[dict]` (`{"job_id": int, "action": str}`, up to 18) | `dict[str, dict]` (string-keyed workflow modal bootstrap bundles in 1 DB cursor) | Any Authenticated | `Workflow` | [x] | [ ] |
| `get_stats` | `user_agent_string: str` | `dict` (client geolocation/OS) | Public / Anvil context | `Launcher`, `Main` | [x] | [ ] |

---

## 2. Maintenance Rule

Whenever a new `@anvil.server.callable` is created or modified in `server_code/BMALocal.py`, update this table with its signature, role requirements, and test tracking checkboxes.
