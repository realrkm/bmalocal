from ._anvil_designer import WorkflowTemplate
from anvil import *
import anvil.server
import anvil.users
import anvil.tables as tables
import anvil.tables.query as q
from anvil.tables import app_tables
import anvil.js
from datetime import date
from .. import ModGetData

class Workflow(WorkflowTemplate):
    STATUS_TO_ACTION = {
        "Checked In": "TECHNICIAN REVIEW",
        "Create Quote": "CREATE QUOTE",
        "Confirm Quote": "CONFIRM QUOTE",
        "In Service": "IN SERVICE",
        "Verify Task": "VERIFY TASK",
        "Issue Invoice": "ISSUE INVOICE",
    }

    def __init__(self, permissions, **properties):
        self.init_components(**properties)

        # Any code you write here will run before the form opens.
        anvil.js.call("replaceBanner")

        self.permissions = permissions
        self._bundle_cache = {}
        self._inflight_bundles = set()

        # Apply permissions to buttons and load the first available subform
        self.apply_permissions()
        self._rt_token = None
        self._rt_conn_token = None
        self.set_event_handler("hide", self.form_hide)

        # Defer dashboard metrics fetch so the Workflow UI renders instantly
        anvil.js.window.setTimeout(self.load_dashboard_data, 10)

    def apply_permissions(self):
        """Apply only WORKFLOW-related permissions and load the available subforms."""
        workflow_perms = self.permissions.get("WORKFLOW", {"main": False, "subs": {}})
        subs = workflow_perms.get("subs", {})

        statuses = [
            "Checked In",
            "Create Quote",
            "Confirm Quote",
            "In Service",
            "Verify Task",
            "Issue Invoice",
            "Ready for Pickup",
        ]

        allowed_items = [s for s in statuses if subs.get(s)]
        self.cmbStatus.items = allowed_items

    def add_item(self, new_item):
        items = list(self.cmbStatus.items or [])
        items.append(new_item)
        self.cmbStatus.items = items

    def refresh(self, **event_args):
        self.set_event_handler("x-refresh", self.refresh)

    def _sync_timer_with_ws(self):
        """Run fallback timer only when WebSocket is disconnected."""
        if not hasattr(self, "timer_update"):
            return
        try:
            rt = getattr(anvil.js.window, "bmaRealtime", None)
            ws_live = bool(rt and rt.isConnected())
        except Exception:
            ws_live = False
        if ws_live:
            self.timer_update.interval = 0
            self.timer_update.enabled = False
        else:
            self.timer_update.interval = 60
            self.timer_update.enabled = True

    def invalidate_job_bundle(self, job_id):
        try:
            self._bundle_cache.pop(int(job_id), None)
        except Exception:
            pass

    def refresh_after_modal(self, job_id=None):
        if job_id is not None:
            self.invalidate_job_bundle(job_id)
        self.load_dashboard_data()
        if self.cmbStatus.selected_value and self.vehicle_repeater.visible:
            try:
                with anvil.server.no_loading_indicator:
                    self.populateCards(
                        self.cmbStatus.selected_value,
                        self.cmbRegNo.selected_value,
                        sync_reg_dropdown=(self.cmbRegNo.selected_value is None),
                    )
            except Exception as e:
                print(f"Workflow modal card refresh skipped: {e}")

    def _on_jobcard_event(self, evt=None):
        entity_id = evt.get("entity_id") if isinstance(evt, dict) else None
        if entity_id is not None:
            self.invalidate_job_bundle(entity_id)
        else:
            self._bundle_cache.clear()
        self.load_dashboard_data()
        if self.cmbStatus.selected_value and self.vehicle_repeater.visible:
            try:
                with anvil.server.no_loading_indicator:
                    self.populateCards(
                        self.cmbStatus.selected_value,
                        self.cmbRegNo.selected_value,
                        sync_reg_dropdown=(self.cmbRegNo.selected_value is None),
                    )
            except Exception as e:
                print(f"Workflow realtime card refresh skipped: {e}")

    def _cleanup_realtime_and_timer(self):
        if hasattr(self, "timer_update"):
            self.timer_update.interval = 0
            self.timer_update.enabled = False
        try:
            rt = getattr(anvil.js.window, "bmaRealtime", None)
            if rt:
                if self._rt_token:
                    rt.unsubscribe(self._rt_token)
                if self._rt_conn_token:
                    rt.offConnectionChange(self._rt_conn_token)
        except Exception:
            pass
        self._rt_token = None
        self._rt_conn_token = None

    def reset_view(self):
        """Reset Workflow filters and card grid when navigating away while keeping RAM bundle cache warm."""
        self.txt_RegNo.text = ""
        self.cmbRegNo.selected_value = None
        self.cmbRegNo.items = []
        self.cmbStatus.selected_value = None
        self.vehicle_repeater.items = []
        self.vehicle_repeater.visible = False

    def form_show(self, **event_args):
        """Set up WebSocket-driven updates (fallback timer only when WS offline)."""
        self._cleanup_realtime_and_timer()
        try:
            rt = getattr(anvil.js.window, "bmaRealtime", None)
            if rt:
                self._rt_token = rt.subscribe("jobcards", self._on_jobcard_event)

                def _on_conn(status):
                    self._sync_timer_with_ws()
                    if status and status.get("reconnected"):
                        self._on_jobcard_event()

                self._rt_conn_token = rt.onConnectionChange(_on_conn)
        except Exception:
            pass
        self._sync_timer_with_ws()
        anvil.js.window.setTimeout(self.load_dashboard_data, 0)

    def form_hide(self, **event_args):
        self._cleanup_realtime_and_timer()
        self.reset_view()

    def timer_update_tick(self, **event_args):
        """Fallback refresh when WebSocket is offline."""
        self.load_dashboard_data()

    def load_dashboard_data(self):
        try:
            with anvil.server.no_loading_indicator:
                all_data = anvil.server.call_s("get_all_jobcards_by_status") or {}

                def _get_count(key):
                    val = all_data.get(key, 0)
                    return len(val) if isinstance(val, (list, dict, tuple)) else (val or 0)

                self.label_CheckedIn.text = f"1. Checked In: {_get_count('Checked In')}"
                self.label_CreateQuote.text = f"2. Create Quote: {_get_count('Create Quote')}"
                self.label_ConfirmQuote.text = f"3. Confirm Quote: {_get_count('Confirm Quote')}"
                self.label_InService.text = f"4. In Service: {_get_count('In Service')}"
                self.label_VerifyTask.text = f"5. Verify Task: {_get_count('Verify Task')}"
                self.label_IssueInvoice.text = f"6. Issue Invoice: {_get_count('Issue Invoice')}"
                self.label_ReadyForPickup.text = f"7. Ready for Pickup: {_get_count('Ready for Pickup')}"

                self.refresh()
        except Exception as e:
            print(f"Workflow load_dashboard_data failed: {e}")

    def _prefetch_bundles(self, specs):
        pending = []
        ids = []
        for entry in specs:
            jid = entry["job_id"]
            if jid not in self._bundle_cache and jid not in self._inflight_bundles:
                self._inflight_bundles.add(jid)
                pending.append(entry)
                ids.append(jid)
        if not pending:
            return
        try:
            with anvil.server.no_loading_indicator:
                batch = anvil.server.call_s("get_workflow_forms_batch", pending) or {}
            for key, bundle in batch.items():
                if bundle is not None:
                    self._bundle_cache[int(key)] = bundle
        except Exception as e:
            print(f"Workflow background batch prefetch skipped: {e}")
        finally:
            for jid in ids:
                self._inflight_bundles.discard(jid)

    def populateCards(self, status, regNo, sync_reg_dropdown=False):
        self.vehicle_repeater.items = []
        self.refresh()

        vehicle_data_source = ModGetData.getTechnicianJobCards(status, regNo) or []
        if sync_reg_dropdown:
            self.cmbRegNo.items = sorted(
                {v["plate"] for v in vehicle_data_source if v.get("plate")}
            )

        subs = self.permissions.get("WORKFLOW", {}).get("subs", {})
        group_size = 3  # Since we are displaying 3 items per row
        grouped_vehicles = []

        for i in range(0, len(vehicle_data_source), group_size):
            group = vehicle_data_source[i : i + group_size]  # returns up to 3 items
            grouped_dict = {
                "left": group[0] if len(group) > 0 else None,
                "middle": group[1] if len(group) > 1 else None,
                "right": group[2] if len(group) > 2 else None,
                "permissions": subs,
                "bundle_cache": self._bundle_cache,
                "workflow_form": self,
            }
            grouped_vehicles.append(grouped_dict)

        self.vehicle_repeater.items = grouped_vehicles

        prefetch_specs = []
        for v in vehicle_data_source[:18]:
            v_status = v.get("status")
            action = self.STATUS_TO_ACTION.get(v_status)
            if action and subs.get(v_status):
                jid = int(v["id"])
                if jid not in self._bundle_cache and jid not in self._inflight_bundles:
                    prefetch_specs.append({"job_id": jid, "action": action})
        if prefetch_specs:
            try:
                anvil.js.window.setTimeout(lambda: self._prefetch_bundles(prefetch_specs), 0)
            except Exception:
                pass

    def cmbStatus_change(self, **event_args):
        """This method is called when an item is selected"""
        self.txt_RegNo.text = ""
        self.cmbRegNo.selected_value = None
        self.vehicle_repeater.visible = True
        self.populateCards(self.cmbStatus.selected_value, None, sync_reg_dropdown=True)
        self.refresh()

    def btn_TransitionToComplete_click(self, **event_args):
        """This method is called when the button is clicked"""
        anvil.server.call("transitionreadyforpickuptocomplete")
        Notification("All 'Ready for Pickup' jobcards have been updated to 'Complete'", title="Success", style="success", timeout=3).show()

    def cmbRegNo_change(self, **event_args):
        """This method is called when an item is selected"""
        self.vehicle_repeater.visible = True
        self.populateCards(self.cmbStatus.selected_value, self.cmbRegNo.selected_value)
        self.refresh()
        
    def btn_Search_click(self, **event_args):
        """This method is called when the button is clicked"""
        regNo = self.txt_RegNo.text
        if not regNo:
            Notification("Sorry, please enter RegNo to proceed", title="Blank Field Found", style="warning", timeout=3).show()
            self.txt_RegNo.focus()
            return
        self.cmbRegNo.items = anvil.server.call("getRegNoUsingStatus", None, regNo)
        
