from ._anvil_designer import DefectsFormTemplate
from .. import SearchRequest
from anvil import *
import anvil.tables as tables
import anvil.tables.query as q
from anvil.tables import app_tables
import anvil.server
import anvil.users
from anvil.js.window import window
import anvil.js
import base64
import time
from .. import ModGetData
from .. import ModNavigation
from datetime import datetime


class DefectsForm(DefectsFormTemplate):
    def __init__(self, defects_data=None, init_data=None, job_id=None, **properties):
        # Set Form properties and Data Bindings.
        self.init_components(**properties)

        self._updated = False
        if defects_data is None and job_id is not None:
            defects_data = [{"ID": job_id}]

        # Store defects_data for later use
        self.defects_data = defects_data

        self.populateForm(defects_data, init_data=init_data)
                
    def refresh(self, **event_args):
        self.set_event_handler("x-refresh", self.refresh)
        

    def populateForm(self, defects_data, init_data=None, **event_args):
        """This method is called when an item is selected"""
        if not defects_data or not defects_data[0].get("ID"):
            return

        job_id = defects_data[0]["ID"]
        if init_data is None:
            init_data = anvil.server.call("get_defects_form_init_data", job_id)

        # 1. Populate staff drop-down
        self.drop_down_staff.items = init_data.get("staff_names", [])

        # 2. Populate defects fields
        defectListData = init_data.get("defects_list", [])
        if defectListData:
            first = defectListData[0]
            self.txtClientInstructions.text = first.get('Instruction') or ""
            self.txtTechNotes.text = first.get('Notes') or ""
            self.txtDefectsList.text = first.get('Defects') or ""
            self.txtPricedDefectsList.text = first.get('PricedDefects') or ""
            self.txtTechnicianPortalRequestedParts.text = first.get("TechnicianPortalRequestedParts") or "None"
            self.txtRequestedParts.text = first.get('RequestedParts') or ""
            self.drop_down_staff.selected_value = first.get("PreparedByStaff")
            self.image_1.source = first.get("Signature")

        # 3. Fallback to job card details if instruction was blank
        if not getattr(self.txtClientInstructions, "text", None):
            fallback = init_data.get("fallback")
            if fallback:
                self.txtClientInstructions.text = fallback.get("ClientInstruction") or ""
                self.txtTechNotes.text = fallback.get("Notes") or ""
            
        #result = anvil.server.call("getDefectsStaffAndSignature",defects_data[0]["ID"])
        #if result: #Return existing details
        #    self.image_1.source = result[0]["Signature"]

        
    def btn_Update_click(self,  **event_args):
        """This method is called when the button is clicked"""
        self.btn_Update.enabled = False
        jobcardID = self.defects_data[0]["ID"]
        instructions= self.txtClientInstructions.text
        notes = self.txtTechNotes.text
        defects = self.txtDefectsList.text
        priceddefects = self.txtPricedDefectsList.text
        parts=self.txtRequestedParts.text
        staffID = self.drop_down_staff.selected_value
        signature = None
            
        
        if not staffID:
            Notification("Sorry, please select staff to proceed", title="Blank Field Found", style="warning", timeout=3).show()
            self.drop_down_staff.focus()
            self.btn_Update.enabled = True
            return
            
        if self.label_staffchanged.text == "Yes":
            try:
                signature = self.signature_form_1.get_signature_image()
            except ValueError:
                Notification("Customer signature is required.", style="warning", timeout=3).show()
                self.btn_Update.enabled = True
                return
                
        existingrecord = anvil.server.call("getJobCardDefects", jobcardID)
        if not existingrecord:
            #Create record first in tbl_techniciandefectsandrequestedparts
            anvil.server.call('saveTecnicianDefectsAndRequestedParts', jobcardID, defects, priceddefects, parts, staffID, signature)
            #Transition Checked In jobcards to Create Quote since data now exists in tbl_techniciandefectsandrequestedparts
            anvil.server.call_s("transitionCheckedInToCreateQuote")
            

        anvil.server.call("updateDefectsList", jobcardID, instructions, notes, defects, priceddefects, parts, staffID, signature)
        
        #Update Blank Defects And Requested Parts
        anvil.server.call_s("updateBlankDefectsAndRequestedParts")
        
        Notification("Update is successful", title="Success", style="success", timeout=3).show()
        self._updated = True
        self.label_staffchanged.text = ""
        self.column_panel_update_signature.visible=False
        defectListData=anvil.server.call("getDefectsList", self.defects_data[0]["ID"])
        self.image_1.source = defectListData[0]["Signature"]
        self.image_1.visible=True
        self.btn_Update.enabled = True
        
        
    def btn_DownloadTechNotes_click(self, **event_args):
        """This method is called when the button is clicked"""
        self.btn_DownloadTechNotes.enabled=False
        jobcardIDWithTechNotes = anvil.server.call("getTechNotes",self.defects_data[0]["ID"])
        # Normalize the check: strip strings and handle casing
        invalid_values = [None, "", "none", "None"]

        # Check if the value is valid
        # We use .strip() if it's a string to handle whitespace-only entries
        val_to_check = jobcardIDWithTechNotes.strip() if isinstance(jobcardIDWithTechNotes, str) else jobcardIDWithTechNotes

        if val_to_check not in invalid_values:
            # Download Tech Notes
            self.downloadTechNotesPdf(self.defects_data[0]["ID"])
            Notification("Tech Notes PDF download is successful", title="Success", style="success", timeout=3).show()
        else:
            Notification("Jobcard has no tech notes", title="Missing Tech Notes", style="danger", timeout=3).show()
        self.btn_DownloadTechNotes.enabled=True 

    def downloadTechNotesPdf(self, job_card_id):
        result = anvil.server.call("get_tech_notes_details_by_job_id", job_card_id)
        if result is None:
            anvil.alert(
                "No data was returned from the server. Please confirm the tech notes data exists.",
                title="Data Error",
                large=False
            )
        else:
            media_object = anvil.server.call('downloadTechNotesPdfForm', job_card_id, "TechNotes")
            anvil.media.download(media_object)
            self.deleteFile(job_card_id, "TechNotes")


    def btn_DownloadDefectsList_click(self, **event_args):
        """This method is called when the button is clicked"""
        self.btn_DownloadDefectsList.enabled=False
        jobcardID = self.defects_data[0]["ID"]
        self.downloadDefectsPdf(jobcardID)
        self.btn_DownloadDefectsList.enabled=True
              
    def downloadDefectsPdf(self, job_card_id):
        #Check for existing data first
        result = anvil.server.call("get_defects_list_details_by_job_id", job_card_id)
        if result is None:
            anvil.alert(
                "No data was returned from the server. Please confirm the defects data exists.",
                title="Data Error",
                large=False
            )
        else:
            media_object = anvil.server.call('downloadDefectsPdfForm', job_card_id, "DefectsList")
            anvil.media.download(media_object)
            self.deleteFile(job_card_id, "DefectsList")

    def btn_DownloadPricedDefectsList_click(self, **event_args):
        """This method is called when the button is clicked"""
        self.btn_DownloadPricedDefectsList.enabled=False
        jobcardID = self.defects_data[0]["ID"]
        self.downloadPricedDefectsPdf(jobcardID)
        self.btn_DownloadPricedDefectsList.enabled=True
        
    def downloadPricedDefectsPdf(self, job_card_id):
        #Check for existing data first
        result = anvil.server.call("get_priced_defects_list_details_by_job_id", job_card_id)
        if result is None:
            anvil.alert(
                "No data was returned from the server. Please confirm the defects data exists.",
                title="Data Error",
                large=False
            )
        else:
            media_object = anvil.server.call('downloadDefectsPdfForm', job_card_id, "PricedDefectsList")
            anvil.media.download(media_object)
            self.deleteFile(job_card_id, "PricedDefectsList")

    def deleteFile(self, jobCardID, docType):
        anvil.server.call("deleteFile", jobCardID, docType)

    def btn_Close_click(self, **event_args):
        """This method is called when the button is clicked"""
        self.raise_event("x-close-alert", value="updated" if getattr(self, "_updated", False) else False)

    def drop_down_staff_change(self, **event_args):
        """This method is called when an item is selected"""
        if self.drop_down_staff.selected_value:
            self.label_staffchanged.text = "Yes"
            notification = Notification(
                "Staff Name Changed",
                title="Update Signature",
                style="danger",
                timeout=3
                )
            notification.show()
           
            self.label_signature.visible=False
            self.image_1.visible=False
            self.column_panel_update_signature.visible=True

    def btn_Search_click(self, **event_args):
        """This method is called when the text in this text box is edited"""
        search_sequence = SearchRequest.begin_search(self, "part", self.drop_down_selectPart)
        search_value = self.text_box_searchPartNo.text.strip()

        if not search_value:
            Notification("Please enter part name or part no. to proceed.", title="Blank Field(s) Found", style="warning", timeout=3).show()
            self.text_box_searchPartNo.focus()
            return

        result = anvil.server.call('getCarPartNameAndNumber', search_value)
        if not SearchRequest.is_latest_search(self, "part", search_sequence):
            return

        #Clear drop down 
        self.drop_down_selectPart.items = ""

        if result:
            self.drop_down_selectPart.items = result 
        else:
            Notification("No records found for the entered part detail.", title="Not Found", style="danger", timeout=3).show()

    def drop_down_selectPart_change(self, **event_args):
        """This method is called when an item is selected"""
        self.txtSellingPrice.text = ModGetData.getSellingPrice(self.drop_down_selectPart.selected_value)

    def btn_IssueInvoice_click(self, **event_args):
        """This method is called when the button is clicked"""
        now_str = datetime.now().strftime("%d-%m-%Y %H:%M:%S")
        anvil.server.call("publish_role_notification",self.defects_data[0]["ID"], f"ready for invoicing - {now_str}" )
        Notification("Alert has been sent successfully", title="Issue Invoice", style="warning", timeout=3).show()


    def btn_IncompleteDefectsInfo_click(self, **event_args):
        """This method is called when the button is clicked"""
        anvil.server.call("publish_defects_notification",self.defects_data[0]["ID"], "defects list incomplete" )
        Notification("Incomplete defects list updated ", title="Success", style="success", timeout=3).show()
        

    def btn_AddMorePartsAndServicesInConfirmedQuote_click(self, **event_args):
        """This method is called when the button is clicked"""
        self.btn_AddMorePartsAndServicesInConfirmedQuote.enabled=False
        result = anvil.server.call("getJobCardRow", self.defects_data[0]["ID"])
        if result["Status"] == "In Service" or result["Status"] == "Verify Task" or  result["Status"] == "Issue Invoice":
            from ..AddMorePartsInConfirmQuote import AddMorePartsInConfirmQuote
            alert(content=AddMorePartsInConfirmQuote(self.defects_data[0]["ID"]), buttons=[], dismissible=False,large=True)
            self._updated = True
            self.btn_AddMorePartsAndServicesInConfirmedQuote.enabled=True
        else:
            Notification("Sorry, you can only update In Service, Verify Task or Issue Invoice jobcards.", title="Workflow Action", style="warning", timeout=3).show()
            self.btn_AddMorePartsAndServicesInConfirmedQuote.enabled=True