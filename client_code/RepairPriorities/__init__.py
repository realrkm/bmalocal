from ._anvil_designer import RepairPrioritiesTemplate
from .. import SearchRequest
from anvil import *
import anvil.server
import anvil.users
import anvil.tables as tables
import anvil.tables.query as q
from anvil.tables import app_tables
from .. import ModGetData
from datetime import date
import anvil.js

class RepairPriorities(RepairPrioritiesTemplate):
    def __init__(self, **properties):
        # Set Form properties and Data Bindings.
        self.init_components(**properties)
        self._priority_cache = {}
        self._part_details_cache = {}

    def refresh(self, **event_args):
        self.set_event_handler("x-refresh", self.refresh)

    def _speculative_warm_priority(self, reg_no):
        if not reg_no or reg_no in self._priority_cache:
            return
        try:
            with anvil.server.no_loading_indicator:
                self._priority_cache[reg_no] = anvil.server.call_s("getPriorityList", regNo=reg_no)
        except Exception:
            pass

    def _speculative_warm_part(self, part_id):
        if not part_id or part_id in self._part_details_cache:
            return
        try:
            with anvil.server.no_loading_indicator:
                self._part_details_cache[part_id] = anvil.server.call_s("get_part_edit_details", part_id)
        except Exception:
            pass

    def btnSearch_click(self, **event_args):
        """This method is called when the button is clicked"""
        search_sequence = SearchRequest.begin_search(self, "registration", self.drop_down_select)
        search_text = self.txt_SearchRegNo.text.strip()

        if not search_text:
            Notification("Please enter Reg No. to proceed.", title="Blank Field(s) Found", style="warning", timeout=3).show()
            self.txt_SearchRegNo.focus()
            return

        result = anvil.server.call('getCarRegNo', search_text=self.txt_SearchRegNo.text)
        if not SearchRequest.is_latest_search(self, "registration", search_sequence):
            return

        if result:
            self.drop_down_select.items = ""
            self.drop_down_select.items = result
            first_reg = result[0][1] if isinstance(result[0], (list, tuple)) else result[0]
            try:
                anvil.js.window.setTimeout(lambda: self._speculative_warm_priority(first_reg), 0)
            except Exception:
                pass
        else:
            Notification("No records found for the entered Reg No.", title="Not Found", style="danger", timeout=3).show()

    def drop_down_select_change(self, **event_args):
        """This method is called when an item is selected"""
        reg_no = self.drop_down_select.selected_value
        if not reg_no:
            self.repeating_panel_assigned_parts.items = []
            return
        if reg_no in self._priority_cache:
            self.repeating_panel_assigned_parts.items = list(self._priority_cache[reg_no])
        else:
            items = anvil.server.call_s('getPriorityList', regNo=reg_no)
            self._priority_cache[reg_no] = items
            self.repeating_panel_assigned_parts.items = items

    def btn_Search_click(self, **event_args):
        """This method is called when the button is clicked"""
        search_sequence = SearchRequest.begin_search(self, "part", self.drop_down_selectPart)
        search_value = self.text_box_searchPartNo.text.strip()

        if not search_value:
            Notification("Please enter part name or part no. to proceed.", title="Blank Field(s) Found", style="warning", timeout=3).show()
            self.text_box_searchPartNo.focus()
            return

        result = anvil.server.call('getCarPartNameAndNumber', search_value)
        if not SearchRequest.is_latest_search(self, "part", search_sequence):
            return

        self.drop_down_selectPart.items = ""

        if result:
            self.drop_down_selectPart.items = result
            first_part_id = result[0][1]
            try:
                anvil.js.window.setTimeout(lambda: self._speculative_warm_part(first_part_id), 0)
            except Exception:
                pass
        else:
            Notification("No records found for the entered part detail.", title="Not Found", style="danger", timeout=3).show()

    def drop_down_selectPart_change(self, **event_args):
        """This method is called when an item is selected"""
        part_id = self.drop_down_selectPart.selected_value
        self.lbl_ID.text = part_id
        if not part_id:
            return
        details = self._part_details_cache.get(part_id)
        if details is None:
            details = anvil.server.call_s("get_part_edit_details", part_id)
            if details:
                self._part_details_cache[part_id] = details
        if not details:
            return
        self.lbl_PartNumber.text = details["part_no"]
        self.lbl_PartName.text = details["part_name"]
        selling = details.get("selling_details")
        if selling is None or selling.get("Amount") is None:
            ModGetData.trackMissingPrice(part_id)
            Notification("Sorry, please enter selling price to proceed.", title="Blank Field(s) Found", style="warning", timeout=3).show()
            self.txtSellingPrice.text = None
        else:
            self.txtSellingPrice.text = selling["Amount"]

    def btn_AddParts_click(self, **event_args):
        """This method is called when the button is clicked"""
        if not self.drop_down_selectPart.selected_value:
            Notification("Sorry, please select car part to proceed.", title="Blank Field(s) Found", style="warning", timeout=3).show()
            self.drop_down_selectPart.focus()
            return
        if not self.txtQuantity.text:
            Notification("Sorry, please enter quantity to proceed.", title="Blank Field(s) Found", style="warning", timeout=3).show()
            self.txtQuantity.focus()
            return
        if not self.txtSellingPrice.text:
            Notification("Sorry, please enter selling price to proceed.", title="Blank Field(s) Found", style="warning", timeout=3).show()
            self.txtSellingPrice.focus()
            return

        if not self.drop_down_selectPriority.selected_value:
            Notification("Sorry, please select priority to proceed.", title="Blank Field(s) Found", style="warning", timeout=3).show()
            self.drop_down_selectPriority.focus()
            return
            
        #Populate data grid with assigned parts
        new_part = {
            "Name": self.lbl_PartName.text,
            "Number": self.lbl_PartNumber.text,
            "Quantity": self.txtQuantity.text,
            "Amount": f"{float(self.txtSellingPrice.text):,.2f}",
            "Priority":self.drop_down_selectPriority.selected_value
        }

        # Append to the repeating panel's items
        current_items = self.repeating_panel_assigned_parts.items
        if not isinstance(current_items, list):
            current_items = []
        updated_items = current_items + [new_part]
        self.repeating_panel_assigned_parts.items = updated_items
        self.refresh()

        #Clear selected items
        self.text_box_searchPartNo.text = ""
        self.drop_down_selectPart.items = []
        self.txtQuantity.text =""
        self.txtSellingPrice.text =""
        self.drop_down_selectPriority.selected_value=None

    def btn_AddServices_click(self, **event_args):
        """This method is called when the button is clicked"""
        if not self.txtServices.text:
            Notification("Sorry, please enter service name to proceed.", title="Blank Field(s) Found", style="warning", timeout=3).show()
            self.txtServices.focus()
            return

        if not self.txtAmount.text:
            Notification("Sorry, please enter amount to proceed.", title="Blank Field(s) Found", style="warning", timeout=3).show()
            self.txtAmount.focus()
            return

        if not self.drop_down_selectPriorityService.selected_value:
            Notification("Sorry, please select priority to proceed.", title="Blank Field(s) Found", style="warning", timeout=3).show()
            self.drop_down_selectPriorityService.focus()
            return
            
        #Populate data grid with assigned parts
        new_service = {
            "Name": self.txtServices.text,
            "Amount": f"{float(self.txtAmount.text):,.2f}",
            "Priority": self.drop_down_selectPriorityService.selected_value
        }

        # Append to the repeating panel's items
        current_items2 = self.repeating_panel_assigned_parts.items
        if not isinstance(current_items2, list):
            current_items2 = []
        updated_items2 = current_items2 + [new_service]
        self.repeating_panel_assigned_parts.items = updated_items2
        self.refresh()

        #Clear selected items
        self.txtServices.text =""
        self.txtAmount.text =""
        self.drop_down_selectPriorityService.selected_value=None

    def btn_Save_click(self, **event_args):
        """This method is called when the button is clicked"""
        self.btn_Save.enabled = False #Prevent multiple clicks
        
        if not self.drop_down_select.selected_value:
            Notification("Sorry, please select Reg No to proceed.", title="Blank Field(s) Found", style="warning", timeout=3).show()
            self.drop_down_select.focus()
            self.btn_Save.enabled = True
            return
        
        rows = self.repeating_panel_assigned_parts.items or []
        
        if not rows:
            Notification("Sorry, please assign parts or service to proceed.", title="Missing Assigned Parts or Service", style="warning", timeout=3).show()
            self.btn_Save.enabled = True
            return
         
        assignedDate = date.today()
        regNo = self.drop_down_select.selected_value

        batch_items = [
            {
                "name": row["Name"],
                "number": row.get("Number", ""),
                "quantity": None if row.get("Quantity") is None else float(row["Quantity"]),
                "amount": float(row["Amount"].replace(",", "")) if "," in str(row["Amount"]) else float(row["Amount"]),
                "priority": row["Priority"],
            }
            for row in rows
        ]
        anvil.server.call("save_repair_priorities_batch", assignedDate, regNo, batch_items)
        self._priority_cache.pop(regNo, None)
            
        Notification("Priority saved successfully and download is initiated", title="Success", style="success", timeout=3).show()
        self.downloadPriorityPdf(regNo)
        # Clear form
        self.clear_form_fields()
        
    def downloadPriorityPdf(self, regNo):
        media_object = anvil.server.call('downloadRevisionPdfForm', regNo, "Priority")
        anvil.media.download(media_object)
        self.deleteFile(regNo, "Priority")
    
    def deleteFile(self, regNo, docType):
        anvil.server.call("deleteRevisionFile", regNo, docType)
    
    def btn_DeleteRow_click(self, **event_args):
        """This method is called when the button is clicked"""
        self.remove_from_parent()
    
    def btn_Download_click(self, **event_args):
        """This method is called when the button is clicked"""
    
        if not self.drop_down_select.selected_value:
            Notification("Sorry, please select Reg No to proceed.", title="Blank Field(s) Found", style="warning", timeout=3).show()
            self.drop_down_select.focus()
            return
        
        elif self.drop_down_select.selected_value:
            existingData = anvil.server.call_s("getPriorityList", self.drop_down_select.selected_value)
            if existingData:
                self.downloadPriorityPdf(self.drop_down_select.selected_value)
            else:
                Notification("Sorry, there's no priority list found for the Reg No", title="Missing Priority List", style="danger", timeout=3).show()
                self.drop_down_select.focus()
                return

    def reset_view(self):
        self.clear_form_fields()

    def clear_form_fields(self):
        """Reset all form fields and clear the repeating panel."""
        self.txt_SearchRegNo.text = ""
        self.drop_down_select.items = []
        self.drop_down_select.selected_value = None
        self.text_box_searchPartNo.text = ""
        self.drop_down_selectPart.items = []
        self.drop_down_selectPart.selected_value = None
        self.lbl_ID.text = ""
        self.lbl_PartNumber.text = ""
        self.lbl_PartName.text = ""
        self.txtQuantity.text = ""
        self.txtSellingPrice.text = ""
        self.drop_down_selectPriority.selected_value = None
        self.txtServices.text = ""
        self.txtAmount.text = ""
        self.drop_down_selectPriorityService.selected_value = None
        self.repeating_panel_assigned_parts.items = []

        self.btn_Save.enabled = True