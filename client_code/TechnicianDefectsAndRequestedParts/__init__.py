from ._anvil_designer import TechnicianDefectsAndRequestedPartsTemplate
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

class TechnicianDefectsAndRequestedParts(TechnicianDefectsAndRequestedPartsTemplate):
    def __init__(self, valueID, init_data=None, from_workflow=False, **properties):
        # Set Form properties and Data Bindings.
        self.init_components(**properties)
        self._saved = False
        self._from_workflow = bool(from_workflow)

        bundle = init_data
        if bundle is None:
            bundle = anvil.server.call_s("get_workflow_form_bootstrap", int(valueID), "TECHNICIAN REVIEW") or {}

        ref_items = bundle.get("job_ref_items") or []
        self.cmbJobCardRef.items = ref_items
        if ref_items:
            self.cmbJobCardRef.selected_value = ref_items[0][1]
        self.txtClientInstructions.text = bundle.get("instructions") or ""
        self.txtTechNotes.text = bundle.get("tech_notes") or ""
        self.drop_down_staff.items = bundle.get("staff_items") or []

    def cmbJobCardRef_change(self, **event_args):
        """This method is called when an item is selected"""
        if not self.cmbJobCardRef.selected_value:
            return
        bundle = anvil.server.call_s(
            "get_workflow_form_bootstrap",
            int(self.cmbJobCardRef.selected_value["ID"]),
            "TECHNICIAN REVIEW",
        ) or {}
        self.txtClientInstructions.text = bundle.get("instructions") or ""
        self.txtTechNotes.text = bundle.get("tech_notes") or ""

    
        
    def btn_Save_click(self, **event_args):
        """This method is called when the button is clicked"""
        self.btn_Save.enabled = False #Prevent multiple clicks

        jobcardref = self.cmbJobCardRef.selected_value['ID']
        defects = self.txtDefectsList.text
        requestedParts = self.txtRequestedParts.text
        status = self.cmbWorkflow.selected_value
        staffID = self.drop_down_staff.selected_value
        
        
        if not self.cmbJobCardRef.selected_value:
            Notification("Sorry, please select job card ref to proceed.", title="Blank Field(s) Found", style="warning", timeout=3).show()
            self.cmbJobCardRef.focus()
            self.btn_Save.enabled = True
            return

        if not self.txtDefectsList.text:
            defects="None"
            
        if not self.txtRequestedParts.text:
            requestedParts="None"
            
        if not self.cmbWorkflow.selected_value:
            Notification("Sorry, please select workflow status to proceed.", title="Blank Field Found", style="warning", timeout=3).show()
            self.cmbWorkflow.focus()
            self.btn_Save.enabled = True
            return
            
        if self.cmbWorkflow.selected_value == "Cancel Jobcard" and not self.text_area_1.text:
            Notification("Sorry, please enter cancellation reason to proceed.", title="Blank Field Found", style="warning", timeout=3).show()
            self.text_area_1.focus()
            self.btn_Save.enabled = True
            return
            
        if not self.drop_down_staff.selected_value:
            Notification("Sorry, please select staff who prepared the defects list.", title="Blank Field Found", style="warning", timeout=3).show()
            self.drop_down_staff.focus()
            self.btn_Save.enabled = True
            return

        try:
            signature = self.signature_form_1.get_signature_image()
        except ValueError:
            Notification("Sorry, please sign defects list to proceed.", title="Missing Signature", style="danger", timeout=3).show()
            self.btn_Save.enabled = True
            return   
                        
        
        anvil.server.call('saveTecnicianDefectsAndRequestedParts', jobcardref, defects, defects, requestedParts, staffID, signature)
        anvil.server.call_s('updateJobCardStatus', jobcardref, status)

        if status == "Cancel Jobcard":
            anvil.server.call("saveCancellationReason", jobcardref, self.text_area_1.text)

        #Update Blank Defects And Requested Parts
        anvil.server.call_s("updateBlankDefectsAndRequestedParts")
        
        Notification("Data saved successfully", title="Success", style="success", timeout=3).show()
        self._saved = True

        # Close Form
        self.btn_Close_click()

    def btn_Close_click(self, **event_args):
        """This method is called when the button is clicked"""
        result = "updated" if getattr(self, "_saved", False) else False
        self.raise_event("x-close-alert", value=result)
        if not getattr(self, "_from_workflow", False) and getattr(self, "_saved", False):
            open_form = get_open_form()
            if open_form and hasattr(open_form, "btn_Workflow_click"):
                open_form.btn_Workflow_click()

    def cmbWorkflow_change(self, **event_args):
        """This method is called when an item is selected"""
        if self.cmbWorkflow.selected_value == "Cancel Jobcard":
            self.text_area_1.visible=True
        else:
            self.text_area_1.visible = False

    
        

 

   