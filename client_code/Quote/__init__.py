from ._anvil_designer import QuoteTemplate
from .. import SearchRequest
from anvil import *
import anvil.server
import anvil.users
import anvil.tables as tables
import anvil.tables.query as q
from anvil.tables import app_tables
import anvil.media
import anvil.js
from .. import ModGetData
from datetime import date
import time

class Quote(QuoteTemplate):
    def __init__(self, valueID, init_data=None, from_workflow=False, **properties):
        # Set Form properties and Data Bindings.
        self.init_components(**properties)
        self._saved = False
        self._from_workflow = bool(from_workflow)
        self._part_details_cache = {}

        bundle = init_data
        if bundle is None:
            bundle = anvil.server.call_s("get_workflow_form_bootstrap", int(valueID), "CREATE QUOTE") or {}

        ref_items = bundle.get("job_ref_items") or []
        self.cmbJobCardRef.items = ref_items
        if ref_items:
            self.cmbJobCardRef.selected_value = ref_items[0][1]
        self.txtClientInstructions.text = bundle.get("instructions") or ""
        self.txtTechNotes.text = bundle.get("tech_notes") or ""
        self.txtDefectsList.text = bundle.get("defects") or ""
        self.txtPricedDefectsList.text = bundle.get("priced_defects") or ""
        self.txtRequestedParts.text = bundle.get("requested_parts") or ""

    def _speculative_warm_part(self, part_id):
        if not part_id or part_id in self._part_details_cache:
            return
        try:
            with anvil.server.no_loading_indicator:
                self._part_details_cache[part_id] = anvil.server.call_s("get_part_edit_details", part_id)
        except Exception:
            pass

    def refresh(self, **event_args):
        self.set_event_handler("x-refresh", self.refresh)

    def cmbJobCardRef_change(self, **event_args):
        """This method is called when an item is selected"""
        if not self.cmbJobCardRef.selected_value:
            return
        bundle = anvil.server.call_s(
            "get_workflow_form_bootstrap",
            int(self.cmbJobCardRef.selected_value["ID"]),
            "CREATE QUOTE",
        ) or {}
        self.txtClientInstructions.text = bundle.get("instructions") or ""
        self.txtTechNotes.text = bundle.get("tech_notes") or ""
        self.txtDefectsList.text = bundle.get("defects") or ""
        self.txtPricedDefectsList.text = bundle.get("priced_defects") or ""
        self.txtRequestedParts.text = bundle.get("requested_parts") or ""

    def btn_Search_click(self, **event_args):
        """This method is called when the text in this text box is edited"""
        search_sequence = SearchRequest.begin_search(self, "part", self.drop_down_selectPart)
        search_value = self.text_box_searchPartNo.text.strip()

        if not search_value:
            Notification("Please enter part name or part no. to proceed.", title="Blank Field(s) Found", style="warning", timeout=3).show()
            self.text_box_searchPartNo.focus()
            return

        result = anvil.server.call("getCarPartNameAndNumber", search_value)
        if not SearchRequest.is_latest_search(self, "part", search_sequence):
            return

        # Clear drop down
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

        # Get current items first
        current_items = self.repeating_panel_assigned_parts.items
        if not isinstance(current_items, list):
            current_items = []

        # Check for duplicate using Name and Number (case-insensitive)
        selected_name = self.lbl_PartName.text.strip().lower()
        selected_number = self.lbl_PartNumber.text.strip().lower()
        already_exists = any(
            item["Name"].strip().lower() == selected_name and
            item["Number"].strip().lower() == selected_number
            for item in current_items
        )

        if already_exists:
            alert(
                f"'{self.lbl_PartName.text}' has already been added.",
                title="Duplicate Part",
                large=False
            )
            return
            
        # Populate data grid with assigned parts
        new_part = {
            "Name": self.lbl_PartName.text,
            "Number": self.lbl_PartNumber.text,
            "Quantity": self.txtQuantity.text,
            "Amount": f"{float(self.txtSellingPrice.text):,.2f}"
        }

        # If this part had no price in the DB, record what the user typed
        ModGetData.recordManualPrice(self.lbl_ID.text, self.txtSellingPrice.text)

        # Append to the repeating panel's items
        current_items = self.repeating_panel_assigned_parts.items
        if not isinstance(current_items, list):
            current_items = []
        updated_items = current_items + [new_part]
        self.repeating_panel_assigned_parts.items = updated_items
        self.refresh()

        # Clear selected items
        self.text_box_searchPartNo.text = ""
        self.drop_down_selectPart.items = []
        self.txtQuantity.text = ""
        self.txtSellingPrice.text = ""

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

        # Get current items first
        current_items2 = self.repeating_panel_assigned_parts.items
        if not isinstance(current_items2, list):
            current_items2 = []

        # Check for duplicate using service Name (case-insensitive)
        entered_name = self.txtServices.text.strip().lower()
        already_exists = any(item["Name"].strip().lower() == entered_name for item in current_items2)

        if already_exists:
            alert(
                f"'{self.txtServices.text.strip()}' has already been added.",
                title="Duplicate Service",
                large=False
            )
            return
            
        # Populate data grid with assigned parts
        new_service = {
            "Name": self.txtServices.text,
            "Amount": f"{float(self.txtAmount.text):,.2f}"
        }

        # Append to the repeating panel's items
        current_items2 = self.repeating_panel_assigned_parts.items
        if not isinstance(current_items2, list):
            current_items2 = []
        updated_items2 = current_items2 + [new_service]
        self.repeating_panel_assigned_parts.items = updated_items2
        self.refresh()

        # Clear selected items
        self.txtServices.text = ""
        self.txtAmount.text = ""

    def insertMissingSellingPrices(self):
        """
        Delegates to ModGetData to update any parts that had no selling price
        in the DB but received a manual price from the user.
        """
        ModGetData.insertMissingSellingPrice()

    def btn_Save_click(self, **event_args):
        """This method is called when the button is clicked"""
        self.btn_Save.enabled = False  # Prevent multiple clicks
        
        if not self.cmbJobCardRef.selected_value:
            Notification("Sorry, please select job card ref to proceed.", title="Blank Field(s) Found", style="warning", timeout=3).show()
            self.cmbJobCardRef.focus()
            self.btn_Save.enabled = True
            return

        rows = self.repeating_panel_assigned_parts.items or []
    
        if not rows and self.cmbWorkflow.selected_value != "Checked In":
            Notification("Sorry, please assign parts or service to proceed.", title="Missing Assigned Parts or Service", style="warning", timeout=3).show()
            self.btn_Save.enabled = True
            return
        
        if not self.cmbWorkflow.selected_value:
            Notification("Sorry, please select workflow status to proceed.", title="Blank Field(s) Found", style="warning", timeout=3).show()
            self.cmbWorkflow.focus()
            self.btn_Save.enabled = True
            return   
        
        assignedDate = date.today()
        jobCardID = self.cmbJobCardRef.selected_value['ID']
        status = self.cmbWorkflow.selected_value
        
        items_to_save = []
        for row in rows:
            name = row['Name']
            number = row.get('Number', "")
            quantity = None if row.get('Quantity') is None else float(row['Quantity'])
            amount = float(row["Amount"].replace(",", "")) if "," in row["Amount"] else float(row["Amount"])
            items_to_save.append({
                'name': name,
                'number': number,
                'quantity': quantity,
                'amount': amount
            })
        
        try:
            anvil.server.call_s('save_quotation_parts_and_services_batch', assignedDate, jobCardID, items_to_save)
        except Exception:
            for it in items_to_save:
                anvil.server.call('saveQuotationPartsAndServices', assignedDate, jobCardID, it['name'], it['number'], it['quantity'], it['amount'])
        
        anvil.server.call_s('updateJobCardStatus', jobCardID, status)
        if status == "Checked In":
            anvil.server.call_s("deleteDefects", jobCardID)
            Notification("Job reverted back to Checked In", title="Success", style="success", timeout=3).show()
        else:
            Notification("Quotation saved successfully and download is initiated", title="Success", style="success", timeout=3).show()
            self.insertMissingSellingPrices()
            self.downloadQuotationPdf(jobCardID)
        
        # Close Form
        self._saved = True
        self.btn_Close_click()
        self.refresh()

    def downloadQuotationPdf(self, jobCardID):
        try:
            media_object = anvil.server.call('createQuotationInvoicePdf', jobCardID, "Quotation")
            anvil.media.download(media_object)
            self.deleteFile(jobCardID, "Quotation")
        except Exception as e:
            Notification(f"PDF download could not be completed: {e}", title="Notice", style="warning", timeout=5).show()

    def deleteFile(self, jobCardID, docType):
        try:
            anvil.server.call("deleteFile", jobCardID, docType)
        except Exception:
            pass

    def btn_Close_click(self, **event_args):
        """This method is called when the button is clicked"""
        result = "updated" if getattr(self, "_saved", False) else False
        self.raise_event("x-close-alert", value=result)
        if not getattr(self, "_from_workflow", False) and getattr(self, "_saved", False):
            open_form = get_open_form()
            if open_form and hasattr(open_form, "btn_Workflow_click"):
                open_form.btn_Workflow_click()

    def btn_DeleteRow_click(self, **event_args):
        """This method is called when the button is clicked"""
        self.remove_from_parent()