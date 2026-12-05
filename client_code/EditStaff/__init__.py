from ._anvil_designer import EditStaffTemplate
from .. import SearchRequest
from anvil import *
import anvil.tables as tables
import anvil.tables.query as q
from anvil.tables import app_tables
import anvil.server
import anvil.users
import anvil.js
from .. import ModGetData
import re


class EditStaff(EditStaffTemplate):
    def __init__(self, **properties):
        self.init_components(**properties)
        self.txt_StaffName.focus()

    def refresh(self, **event_args):
        self.set_event_handler("x-refresh", self.refresh)

    def btn_Search_click(self, **event_args):
        """Return staff records to drop down component."""
        search_sequence = SearchRequest.begin_search(self, "staff", self.drop_down_selectName)
        valueName = self.txt_StaffName.text
        if valueName:
            results = anvil.server.call("getStaffByName", valueName)
            if not SearchRequest.is_latest_search(self, "staff", search_sequence):
                return
            self.drop_down_selectName.items = results
        else:
            Notification("Sorry, please enter staff name to procced", title="Blank Field(s) Found", style="warning", timeout=3).show()
            return

    def drop_down_selectName_change(self, **event_args):
        """Populate staff fields from RAM cache when warm, otherwise fetch by ID."""
        selected_id = self.drop_down_selectName.selected_value
        if selected_id is None:
            return
        cached = getattr(ModGetData, "peekStaffReportCached", lambda: None)()
        match = next((r for r in (cached or ()) if r.get("ID") == selected_id), None)
        if match is not None:
            self.txt_name.text = match["Fullname"]
            self.txt_phone.text = match["Phone"]
            self.drop_down_archived.selected_value = match["Active"]
            return
        x = anvil.server.call("get_staff_details", selected_id)
        self.txt_name.text = x[0]["Fullname"]
        self.txt_phone.text = x[0]["Phone"]
        self.drop_down_archived.selected_value = x[0]["Active"]
        

    def btn_Update_click(self, **event_args):
        """This method is called when the 'Save and New' button is clicked"""
        self.btn_Update.enabled = False  # Disable button to prevent multiple clicks


        if self.drop_down_selectName.selected_value is None:
            Notification("Please select staff's name to proceed.", style="warning", timeout=3).show()
            self.drop_down_selectName.focus()
            self.btn_Update.enabled = True
            return
        else:
            staff_id = self.drop_down_selectName.selected_value
        
        name = self.txt_name.text.strip().upper()
        phone = self.txt_phone.text.strip()
        archived = self.drop_down_archived.selected_value


        # Validation
        if not name:
            Notification("Please enter staff's fullname.", style="warning", timeout=3).show()
            self.txt_name.focus()
            self.btn_Update.enabled = True
            return
        elif any(char.isdigit() for char in name):
            Notification("Full name should not contain any numbers.", style="warning", timeout=3).show()
            self.txt_name.text = ""
            self.txt_name.focus()
            self.btn_Update.enabled = True
            return
            """
        elif not phone:
            Notification("Please enter staff's phone number.", timeout=3).show()
            self.txt_phone.focus()
            self.btn_Update.enabled = True
            return
        elif not re.match(
            r"^\+?1?[-.\s]?\(?[0-9]{3}\)?[-.\s]?[0-9]{3}[-.\s]?[0-9]{4}$", phone
        ):
            Notification("Please enter a valid phone number", timeout=3).show()
            self.txt_phone.text = ""
            self.txt_phone.focus()
            self.btn_Update.enabled = True
            return
            """
        elif not archived:
            Notification("Please select active status.", style="warning", timeout=3).show()
            self.drop_down_archived.focus()
            self.btn_Update.enabled =True
            return

        if self.drop_down_archived.selected_value == "Yes":
            archived = 1
        else:
            archived = 0
            
        # Save data
        anvil.server.call(
            "update_staff_data", name, phone, archived, staff_id
        )
        Notification("Staff updated successfully.", title="Success", style="success", timeout=3).show()

        # Clear form
        self.btn_Close_click()

    def btn_Close_click(self, **event_args):
        """This method is called when the button is clicked"""
        self.raise_event("x-close-alert", value=True)
