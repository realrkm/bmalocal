from ._anvil_designer import InvoiceTemplate
from .. import SearchRequest
from anvil import *
import anvil.tables as tables
import anvil.tables.query as q
from anvil.tables import app_tables
import anvil.server
import anvil.users
import anvil.js
from .. import ModGetData
from datetime import date


class Invoice(InvoiceTemplate):
    def __init__(self, valueID, init_data=None, from_workflow=False, **properties):
        # Set Form properties and Data Bindings.
        self.init_components(**properties)
        self._saved = False
        self._from_workflow = bool(from_workflow)
        self._part_details_cache = {}

        bundle = init_data
        if bundle is None:
            bundle = anvil.server.call_s("get_workflow_form_bootstrap", int(valueID), "ISSUE INVOICE") or {}

        ref_items = bundle.get("job_ref_items") or []
        self.cmbJobCardRef.items = ref_items
        if ref_items:
            self.cmbJobCardRef.selected_value = ref_items[0][1]
        self.txtClientInstructions.text = bundle.get("instructions") or ""
        self.txtTechNotes.text = bundle.get("tech_notes") or ""
        self.txtDefectsList.text = bundle.get("defects") or ""
        self.txtRequestedParts.text = bundle.get("requested_parts") or ""
        self.repeating_panel_assigned_parts.items = list(bundle.get("assigned_parts") or [])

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
            "ISSUE INVOICE",
        ) or {}
        self.txtClientInstructions.text = bundle.get("instructions") or ""
        self.txtTechNotes.text = bundle.get("tech_notes") or ""
        self.txtDefectsList.text = bundle.get("defects") or ""
        self.txtRequestedParts.text = bundle.get("requested_parts") or ""
        self.repeating_panel_assigned_parts.items = list(bundle.get("assigned_parts") or [])

    def cmbCarParts_show(self, **event_args):
        """This method is called when the DropDown is shown on the screen"""
        self.cmbCarParts.items = ModGetData.getCarPartNames()
        self.refresh()

    def cmbCarParts_change(self, **event_args):
        """This method is called when an item is selected"""
        selected = self.cmbCarParts.selected_value
        if not selected:
            self.cmbPartNumber.selected_value = None
            self.cmbPartNumber.items= ""
            self.txtQuantity.text = ""
            self.txtSellingPrice.text = ""
        else:
            self.cmbPartNumber.selected_value = None
            self.cmbPartNumber.items = ModGetData.getCarPartNumber(selected['Name'])
            self.txtQuantity.text = ""
            self.txtSellingPrice.text = ""
            self.refresh()

    def cmbPartNumber_change(self, **event_args):
        """This method is called when an item is selected"""
        self.txtSellingPrice.text = ModGetData.getSellingPrice(self.cmbPartNumber.selected_value['ID'])
        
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
        textSellingPrice = str(self.txtSellingPrice.text).strip()
    
        if not self.drop_down_selectPart.selected_value:
            Notification("Sorry, please select car part to proceed.", title="Blank Field(s) Found", style="warning", timeout=3).show()
            self.drop_down_selectPart.focus()
            return
        if not self.txtQuantity.text:
            Notification("Sorry, please enter quantity to proceed.", title="Blank Field(s) Found", style="warning", timeout=3).show()
            self.txtQuantity.focus()
            return
        if textSellingPrice == "":
            Notification("Sorry, please enter the selling price to proceed.", title="Blank Field(s) Found", style="warning", timeout=3).show()
            self.txtSellingPrice.focus()
            return
    
        # Get current items first
        current_items = self.repeating_panel_assigned_parts.items
        if not isinstance(current_items, list):
            current_items = []
    
        #  Check for duplicate using Name and Number (case-insensitive)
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
            "Amount": f"{float(self.txtSellingPrice.text):,.2f}",
            "CarPartID": self.lbl_ID.text
        }

        # If this part had no price in the DB, record what the user typed
        ModGetData.recordManualPrice(self.lbl_ID.text, self.txtSellingPrice.text)

        self.repeating_panel_assigned_parts.items = current_items + [new_part]
        self.refresh()
    
        # Clear selected items
        self.text_box_searchPartNo.text = ""
        self.drop_down_selectPart.items = []
        self.txtQuantity.text = ""
        self.txtSellingPrice.text = ""


    def btn_AddServices_click(self, **event_args):
        """This method is called when the button is clicked"""
        textAmount = str(self.txtAmount.text).strip()
    
        if not self.txtServices.text:
            Notification("Sorry, please enter service name to proceed.", title="Blank Field(s) Found", style="warning", timeout=3).show()
            self.txtServices.focus()
            return
        if textAmount == "":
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
    
        # Populate data grid with assigned services
        new_service = {
            "Name": self.txtServices.text,
            "Amount": f"{float(self.txtAmount.text):,.2f}"
        }
    
        self.repeating_panel_assigned_parts.items = current_items2 + [new_service]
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
        self.btn_Save.enabled = False #Prevent multiple button clicks
        if not self.cmbJobCardRef.selected_value:
            Notification("Sorry, please select job card ref to proceed.", title="Blank Field(s) Found", style="warning", timeout=3).show()
            self.cmbJobCardRef.focus()
            self.btn_Save.enabled = True
            return

        if not self.cmbWorkflow.selected_value:
            Notification("Sorry, please select the next workflow status to proceed.", title="Blank Field(s) Found", style="warning", timeout=3).show()
            self.cmbWorkflow.focus()
            self.btn_Save.enabled = True
            return

        customerData = self.repeating_panel_assigned_parts.items or []
        if not customerData:
            Notification("Sorry, please assign parts or service to proceed.", title="Missing Assigned Parts or Service", style="warning", timeout=3).show()
            self.btn_Save.enabled = True
            return

        assignedDate = date.today()
        jobCardID = self.cmbJobCardRef.selected_value['ID']
        status = self.cmbWorkflow.selected_value

        items = []
        for row in customerData:
            item_name = row.get('Name')
            number = row.get('Number', "")
            quantity = None if row.get('Quantity') is None else float(row['Quantity'])
            amount = float(row["Amount"].replace(",", "")) if "," in row["Amount"] else float(row["Amount"])
            final_id = row.get("CarPartID")
            if final_id is None and number:
                CarPartID_result = anvil.server.call("getCarPartIDWithNumber", number)
                final_id = CarPartID_result[0] if CarPartID_result else None

            items.append({
                "name": item_name,
                "number": number,
                "quantity": quantity,
                "amount": amount,
                "CarPartID": final_id
            })

        anvil.server.call('saveInvoice', assignedDate, jobCardID, items)
        anvil.server.call_s('updateJobCardStatus', jobCardID, status)

        Notification("Invoice saved successfully and download is initiated.", title="Success", style="success", timeout=3).show()
        self.insertMissingSellingPrices()
        self.downloadInvoicePdf(jobCardID)

        # Close Form
        self._saved = True
        self.btn_Close_click()
        self.refresh()

    def downloadInvoicePdf(self, jobCardID):
        media_object = anvil.server.call('createQuotationInvoicePdf', jobCardID, "Invoice")
        anvil.media.download(media_object)
        self.deleteFile(jobCardID, "Invoice")

    def deleteFile(self, jobCardID, docType):
        anvil.server.call("deleteFile", jobCardID, docType)

    def btn_Close_click(self, **event_args):
        """This method is called when the button is clicked"""
        result = "updated" if getattr(self, "_saved", False) else False
        self.raise_event("x-close-alert", value=result)
        if not getattr(self, "_from_workflow", False) and getattr(self, "_saved", False):
            open_form = get_open_form()
            if open_form and hasattr(open_form, "btn_Workflow_click"):
                open_form.btn_Workflow_click()

    



    
