from ._anvil_designer import UserRolesAndPermissionsTemplate
from anvil import *
import anvil.server
import anvil.users
import anvil.tables as tables
import anvil.tables.query as q
from anvil.tables import app_tables
import anvil.js
from .. import ModGetData
from .. import ModCache


class UserRolesAndPermissions(UserRolesAndPermissionsTemplate):
    def __init__(self, **properties):
        self.init_components(**properties)
        self._prewarmed_roles_modal = None
        self._prewarmed_view_modal = None
        self.set_event_handler("show", self._on_form_show)

        cached_roles = ModCache.get_cached("roles_dropdown")
        if cached_roles is not None:
            self.drop_down_selectrole.items = cached_roles
        else:
            try:
                anvil.js.window.setTimeout(lambda: self.refresh_roles(force_refresh=False), 0)
            except Exception:
                self.refresh_roles(force_refresh=False)

        # Set checkbox tags
        self.chk_contact.tag = "CONTACT"
        self.chk_clients.tag = "Clients"
        self.chk_technicians.tag = "Technicians"
        self.chk_staffs.tag = "Staff"
        self.chk_jobcard.tag = "JOB CARD"
        self.chk_booking.tag = "BOOKING"
        self.chk_workflow.tag = "WORKFLOW"
        self.chk_checkedin.tag = "Checked In"
        self.chk_createquote.tag = "Create Quote"
        self.chk_confirmquote.tag = "Confirm Quote"
        self.chk_inservice.tag = "In Service"
        self.chk_verifytask.tag = "Verify Task"
        self.chk_issueinvoice.tag = "Issue Invoice"
        self.chk_readyforpickup.tag = "Ready for Pickup"
        self.chk_tracker.tag = "TRACKER"
        self.chk_revision.tag = "REVISION"
        self.chk_interimquote.tag = "Interim Quote"
        self.chk_amendedinvoice.tag = "Amended Invoice"
        self.chk_repairpriorities.tag = "Repair Priorities"
        self.chk_brandcomparison.tag = "Brand Comparison"
        self.chk_payment.tag = "PAYMENT"
        self.chk_inventory.tag ="INVENTORY"
        self.chk_addnewparts.tag = "Add New Parts"
        self.chk_addmorestock.tag = "Add More Stock"
        self.chk_stocktaking.tag="Stock Taking"
        self.chk_report.tag = "REPORTS"
        self.chk_clientreport.tag = "Client Report"
        self.chk_cardetailsreport.tag = "Car Details Report"
        self.chk_techniciansreport.tag = "Technicians Report"
        self.chk_staffreports.tag = "Staffs Report"
        self.chk_inventoryreport.tag = "Inventory Report"
        self.chk_quoteinvoicereport.tag = "Quote And Invoice Report"
        self.chk_paymentreport.tag = "Payment Report"
        self.chk_MonthlySchedule.tag = "Monthly Schedule"
        self.chk_ServiceHistory.tag = "Service History"
        self.chk_partshub.tag = "PARTS HUB"
        self.chk_partscatalog.tag = "Parts Catalog"
        self.chk_ordertracking.tag = "Order Tracking"
        self.chk_settings.tag = "SETTINGS"
        self.chk_useraccounts.tag = "User Accounts"
        self.chk_roleasandpermissions.tag = "Roles And Permissions"
        self.chk_reset.tag = "RESET"
        self.chk_faq.tag = "FAQs"
        self.chk_technician_portal.tag="TECHNICIAN PORTAL"

        # Define sections with their subsections
        self.sections = {
            "CONTACT": [self.chk_clients, self.chk_technicians, self.chk_staffs],
            "JOB CARD": [],
            "BOOKING": [],
            "WORKFLOW": [
                self.chk_checkedin, self.chk_createquote, self.chk_confirmquote,
                self.chk_inservice, self.chk_verifytask, self.chk_issueinvoice, self.chk_readyforpickup
            ],
            "TRACKER": [],
            "REVISION": [
                self.chk_interimquote, self.chk_amendedinvoice,
                self.chk_repairpriorities, self.chk_brandcomparison
            ],
            "PAYMENT": [],
            "INVENTORY": [self.chk_addnewparts, self.chk_addmorestock, self.chk_stocktaking],
            "REPORTS": [
                self.chk_clientreport, self.chk_cardetailsreport, self.chk_techniciansreport,
                self.chk_staffreports, self.chk_inventoryreport, self.chk_quoteinvoicereport, 
                self.chk_paymentreport, self.chk_MonthlySchedule, self.chk_ServiceHistory
            ],
            "PARTS HUB": [self.chk_partscatalog, self.chk_ordertracking],
            "SETTINGS": [self.chk_useraccounts, self.chk_roleasandpermissions],
            "RESET": [],
            "FAQs": [],
            "TECHNICIAN PORTAL": [self.chk_technician_portal],
        }

        # Map main checkboxes
        self.main_checkboxes = {
            "CONTACT": self.chk_contact,
            "JOB CARD": self.chk_jobcard,
            "BOOKING": self.chk_booking,
            "WORKFLOW": self.chk_workflow,
            "TRACKER": self.chk_tracker,
            "REVISION": self.chk_revision,
            "PAYMENT": self.chk_payment,
            "INVENTORY": self.chk_inventory,
            "REPORTS": self.chk_report,
            "PARTS HUB": self.chk_partshub,
            "SETTINGS": self.chk_settings,
            "RESET": self.chk_reset,
            "FAQs":self.chk_faq,
            "TECHNICIAN PORTAL": self.chk_technician_portal,
        }

        # Attach handlers only for main checkboxes
        for section, main_chk in self.main_checkboxes.items():
            main_chk.set_event_handler("change", self.main_checkbox_changed)

    # --- Main Checkbox Logic (controls subs) ---
    def main_checkbox_changed(self, **event_args):
        checkbox = event_args['sender']
        section = self.get_section_from_checkbox(checkbox)
        subs = self.sections.get(section, [])
        for sub in subs:
            sub.checked = checkbox.checked

    # --- Helpers ---
    def get_section_from_checkbox(self, checkbox):
        for section, chk in self.main_checkboxes.items():
            if chk == checkbox:
                return section
        return None

    def refresh_roles(self, force_refresh=False):
        try:
            with anvil.server.no_loading_indicator:
                if not force_refresh and ModCache.get_cached("roles_dropdown") is None:
                    ModGetData.warmSettingsCaches()
                self.drop_down_selectrole.items = ModGetData.getRolesCached(force_refresh=force_refresh) or []
            self._prewarmed_roles_modal = None
            self._prewarmed_view_modal = None
        except Exception:
            pass

    def _prewarm_modals(self):
        try:
            if self._prewarmed_roles_modal is None:
                from ..Roles import Roles
                self._prewarmed_roles_modal = Roles()
            if self._prewarmed_view_modal is None:
                from ..ViewRoles import ViewRoles
                self._prewarmed_view_modal = ViewRoles()
        except Exception:
            pass

    def _on_form_show(self, **event_args):
        cached_roles = ModCache.get_cached("roles_dropdown")
        if cached_roles is not None and self.drop_down_selectrole.items != cached_roles:
            self.drop_down_selectrole.items = cached_roles
        try:
            anvil.js.window.setTimeout(self._prewarm_modals, 20)
        except Exception:
            pass

    def btn_AddRole_click(self, **event_args):
        modal = self._prewarmed_roles_modal
        self._prewarmed_roles_modal = None
        if modal is None:
            from ..Roles import Roles
            modal = Roles()
        outcome = alert(content=modal, buttons=[], dismissible=False, large=True)
        if outcome == "updated":
            self.refresh_roles(force_refresh=True)
        try:
            anvil.js.window.setTimeout(self._prewarm_modals, 15)
        except Exception:
            pass

    def btn_UpdateRoleAndPermissions_click(self, **event_args):
        role_id = self.drop_down_selectrole.selected_value
        
        if not role_id:
            Notification("Please select a role before saving permissions.", title="Missing Role", style="danger", timeout=3).show()
            return


        # 1. Resolve role name from dropdown items
        role_name = None
        for item in (self.drop_down_selectrole.items or []):
            if isinstance(item, (list, tuple)) and len(item) == 2:
                if item[1] == role_id:
                    role_name = item[0]
                    break
            elif item == role_id:
                role_name = item
                break

        is_admin = (role_name == "Administrator" or role_id == 1)

        # 2. Check if SETTINGS (main checkbox or any sub-permission) is checked
        settings_selected = self.chk_settings.checked or any(sub.checked for sub in self.sections.get("SETTINGS", []))

        # 3. Restrict SETTINGS to Administrator only
        if not is_admin and settings_selected:
            Notification(
                "The SETTINGS role is restricted to those with Administrator privileges.",
                title="Permission Restricted",
                style="danger",
                timeout=4
            ).show()
            return

        selected_permissions = {}

        # Collect checked states
        for section, main_chk in self.main_checkboxes.items():
            subs = self.sections.get(section, [])
            selected_permissions[section] = {
                "main": main_chk.checked,
                "subs": {sub.tag: sub.checked for sub in subs}
            }

        # Check if at least one permission is selected
        any_selected = any(
            section_data["main"] or any(section_data["subs"].values())
            for section_data in selected_permissions.values()
        )

        if not any_selected:
            Notification("Please select at least one permission before saving.", title="No Permissions Selected", style="warning", timeout=3).show()
            return

        # Send to server
        anvil.server.call("save_user_permissions", role_id, selected_permissions)
        ModCache.invalidate_key("roles_permissions_html")
        self._prewarmed_view_modal = None
        Notification("Permissions saved successfully", title="Success", style="success", timeout=3).show()

        # Reload Form
        self.reset_form()


    def btn_ViewRoles_click(self, **event_args):
        """Open pre-warmed ViewRoles modal immediately."""
        modal = self._prewarmed_view_modal
        self._prewarmed_view_modal = None
        if modal is None:
            from ..ViewRoles import ViewRoles
            modal = ViewRoles()
        alert(content=modal, buttons=[], dismissible=False, large=True)
        try:
            anvil.js.window.setTimeout(self._prewarm_modals, 15)
        except Exception:
            pass

    def refresh(self, **event_args):
        self.set_event_handler("x-refresh", self.refresh)

    def reset_view(self):
        """Reset role dropdown and permission checkboxes in memory without server calls."""
        cached_roles = ModCache.get_cached("roles_dropdown")
        if cached_roles is not None:
            self.drop_down_selectrole.items = cached_roles
        self.drop_down_selectrole.selected_value = None
        for chk in self.main_checkboxes.values():
            chk.checked = False
        for subs in self.sections.values():
            for chk in subs:
                chk.checked = False

    def reset_form(self):
        """Called when resetting the form"""
        self.drop_down_selectrole.items = ModGetData.getRolesCached() or []
        self.reset_view()
        self.refresh()

    

    
