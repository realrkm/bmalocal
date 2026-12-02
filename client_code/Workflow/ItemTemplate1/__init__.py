from ._anvil_designer import ItemTemplate1Template
from anvil import *
import anvil.server
import anvil.js
from ...TechnicianDefectsAndRequestedParts import TechnicianDefectsAndRequestedParts
from ...Quote import Quote
from ...DuplicateEntries import DuplicateEntries
from ...ConfirmQuote import ConfirmQuote
from ...InServiceForm import InServiceForm
from ...VerifyTask import VerifyTask
from ...Invoice import Invoice


class ItemTemplate1(ItemTemplate1Template):

    STATUS_TO_BUTTON = {
        "Checked In": "TECHNICIAN REVIEW",
        "Create Quote": "CREATE QUOTE",
        "Confirm Quote": "CONFIRM QUOTE",
        "In Service": "IN SERVICE",
        "Verify Task": "VERIFY TASK",
        "Issue Invoice": "ISSUE INVOICE",
    }

    ACTION_TO_FORM = {
        "TECHNICIAN REVIEW": TechnicianDefectsAndRequestedParts,
        "CREATE QUOTE": Quote,
        "CONFIRM QUOTE": ConfirmQuote,
        "IN SERVICE": InServiceForm,
        "VERIFY TASK": VerifyTask,
        "ISSUE INVOICE": Invoice,
    }

    def __init__(self, **properties):
        self.init_components(**properties)

        self.permissions = self.item.get("permissions", {})
        bundle_cache = self.item.get("bundle_cache")
        self._bundle_cache = bundle_cache if isinstance(bundle_cache, dict) else {}
        self._workflow_form = self.item.get("workflow_form")
        self._prewarmed_forms = {}

        # Build 3 cards using one shared function
        self._build_card(
            self.item.get("left"),
            self.left_card_panel,
            self.button_details,
            prefix="",
        )
        self._build_card(
            self.item.get("middle"),
            self.middle_card_panel,
            self.button_details_1,
            prefix="_1",
        )
        self._build_card(
            self.item.get("right"),
            self.right_card_panel,
            self.button_details_2,
            prefix="_2",
        )

    # ------------------------------------------------------------
    # HELPERS
    # ------------------------------------------------------------
    def has_permission(self, status):
        """Return True if this user has permission for this status."""
        return self.permissions.get(status, False)

    def _ensure_bundle(self, job_id, action_text):
        jid = int(job_id)
        bundle = self._bundle_cache.get(jid)
        if bundle is None:
            with anvil.server.no_loading_indicator:
                bundle = anvil.server.call_s("get_workflow_form_bootstrap", jid, action_text)
            if bundle is not None:
                self._bundle_cache[jid] = bundle
        return bundle

    def _prewarm_card_modal(self, prefix, record_id, action_text):
        if not record_id or not action_text or prefix in self._prewarmed_forms:
            return
        form_class = self.ACTION_TO_FORM.get(action_text)
        if not form_class:
            return
        try:
            jid = int(record_id)
            bundle = self._ensure_bundle(jid, action_text) or {}
            if action_text == "CREATE QUOTE" and (bundle.get("duplicate_count") or 0) > 1:
                modal = DuplicateEntries(jid, init_data=bundle.get("duplicate_entries") or [])
                self._prewarmed_forms[prefix] = ("DUPLICATE", modal)
            else:
                modal = form_class(jid, init_data=bundle)
                try:
                    modal._from_workflow = True
                except Exception:
                    pass
                self._prewarmed_forms[prefix] = ("ACTION", modal)
        except Exception:
            pass

    def _attach_button_prewarm(self, button, prefix, record_id, action_text):
        def _on_intent(_evt=None):
            self._prewarm_card_modal(prefix, record_id, action_text)

        try:
            dom_node = anvil.js.get_dom_node(button)
            dom_node.addEventListener("pointerenter", _on_intent, {"passive": True})
            dom_node.addEventListener("mousedown", _on_intent, {"passive": True})
            dom_node.addEventListener("touchstart", _on_intent, {"passive": True})
        except Exception:
            pass

    def _build_card(self, data, panel, button, prefix=""):
        """Generic builder for left/middle/right cards."""
        if not data:
            panel.visible = False
            return

        # Fill labels dynamically using prefix
        record_id = data["id"]
        getattr(self, f"id{prefix}").text = str(record_id)
        getattr(self, f"label_make{prefix}").text = f"Make: {data['make']}"
        getattr(self, f"label_owner{prefix}").text = f"Job Card Ref: {data['jobcardref']}"
        getattr(self, f"label_plate{prefix}").text = f"Plate: {data['plate']}"
        getattr(self, f"label_chassis{prefix}").text = f"Chassis: {data['chassis']}"
        getattr(self, f"label_instruction{prefix}").text = f"Instruction: {data['instruction']}"
        getattr(self, f"label_date{prefix}").text = f"Due Date: {data['date'].strftime('%b %d, %Y')}"

        getattr(self, f"label_status{prefix}").text = data["status"]
        getattr(self, f"label_technician{prefix}").text = data["technician"]

        # Color coding (unified)
        getattr(self, f"label_status{prefix}").foreground = "#6AA84F"
        getattr(self, f"label_technician{prefix}").foreground = "#6AA84F"

        # Setup button based on permissions
        status = data["status"]

        if status in self.STATUS_TO_BUTTON and self.has_permission(status):
            action_text = self.STATUS_TO_BUTTON[status]
            button.text = action_text
            button.visible = True
            self._attach_button_prewarm(button, prefix, record_id, action_text)
        else:
            button.visible = False

    # ------------------------------------------------------------
    # BUTTON CLICK HANDLERS (LEFT / MIDDLE / RIGHT)
    # ------------------------------------------------------------
    def _handle_button_click(self, btn, record_id, action_text, prefix=""):
        btn.enabled = False
        try:
            prewarmed = self._prewarmed_forms.pop(prefix, None)
            if prewarmed is None:
                self._prewarm_card_modal(prefix, record_id, action_text)
                prewarmed = self._prewarmed_forms.pop(prefix, None)
            if not prewarmed:
                return

            kind, modal_instance = prewarmed
            jid = int(record_id)
            if self._workflow_form is not None and hasattr(self._workflow_form, "reset_view"):
                self._workflow_form.reset_view()

            if kind == "DUPLICATE":
                alert(content=modal_instance, dismissible=False, large=True)
                self._bundle_cache.pop(jid, None)
                if self._workflow_form is None:
                    try:
                        anvil.js.window.setTimeout(
                            lambda: self._prewarm_card_modal(prefix, jid, action_text),
                            0,
                        )
                    except Exception:
                        pass
            else:
                res = alert(content=modal_instance, buttons=[], dismissible=False, large=True)
                if res == "updated":
                    if self._workflow_form is not None and hasattr(self._workflow_form, "refresh_after_modal"):
                        self._workflow_form.refresh_after_modal(jid)
                    else:
                        self._bundle_cache.pop(jid, None)
                elif self._workflow_form is None:
                    # Standalone card row closed without saving; re-stage a clean prewarmed form asynchronously
                    try:
                        anvil.js.window.setTimeout(
                            lambda: self._prewarm_card_modal(prefix, jid, action_text),
                            0,
                        )
                    except Exception:
                        pass
        finally:
            btn.enabled = True

    # ---- LEFT ----
    def button_details_click(self, **event_args):
        self._handle_button_click(
            self.button_details,
            self.id.text,
            self.button_details.text,
            prefix="",
        )

    # ---- MIDDLE ----
    def button_details_1_click(self, **event_args):
        self._handle_button_click(
            self.button_details_1,
            self.id_1.text,
            self.button_details_1.text,
            prefix="_1",
        )

    # ---- RIGHT ----
    def button_details_2_click(self, **event_args):
        self._handle_button_click(
            self.button_details_2,
            self.id_2.text,
            self.button_details_2.text,
            prefix="_2",
        )
