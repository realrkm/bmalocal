from ._anvil_designer import InServiceFormTemplate
from anvil import *
import anvil.tables as tables
import anvil.tables.query as q
from anvil.tables import app_tables
import anvil.server
import anvil.users
import anvil.media
import anvil.js
from .. import ModGetData
from datetime import date

class InServiceForm(InServiceFormTemplate):
    def __init__(self, valueID, init_data=None, from_workflow=False, **properties):
        # Set Form properties and Data Bindings.
        self.init_components(**properties)
        self._saved = False
        self._from_workflow = bool(from_workflow)

        bundle = init_data
        if bundle is None:
            bundle = anvil.server.call_s("get_workflow_form_bootstrap", int(valueID), "IN SERVICE") or {}

        ref_items = bundle.get("job_ref_items") or []
        self.cmbJobCardRef.items = ref_items
        if ref_items:
            self.cmbJobCardRef.selected_value = ref_items[0][1]
        self.txtClientInstructions.text = bundle.get("instructions") or ""
        self.text_box_technician.text = bundle.get("assigned_technician") or ""
        self.txtTechNotes.text = bundle.get("tech_notes") or ""
        self.txtDefectsList.text = bundle.get("defects") or ""
        self.txtRequestedParts.text = bundle.get("requested_parts") or ""
        self.repeating_panel_1.items = list(bundle.get("feedback_items") or [])

    def cmbJobCardRef_change(self, **event_args):
        """This method is called when an item is selected"""
        if not self.cmbJobCardRef.selected_value:
            return
        bundle = anvil.server.call_s(
            "get_workflow_form_bootstrap",
            int(self.cmbJobCardRef.selected_value["ID"]),
            "IN SERVICE",
        ) or {}
        self.txtClientInstructions.text = bundle.get("instructions") or ""
        self.text_box_technician.text = bundle.get("assigned_technician") or ""
        self.txtTechNotes.text = bundle.get("tech_notes") or ""
        self.txtDefectsList.text = bundle.get("defects") or ""
        self.txtRequestedParts.text = bundle.get("requested_parts") or ""
        self.repeating_panel_1.items = list(bundle.get("feedback_items") or [])

    def btn_Save_click(self, **event_args):
        """This method is called when the button is clicked"""
        self.btn_Save.enabled = False #Prevent multiple clicks
        
        if not self.cmbWorkflow.selected_value:
            Notification("Sorry, please select the next workflow status to proceed.", title="Blank Field(s) Found", style="warning", timeout=3).show()
            self.cmbWorkflow.focus()
            self.btn_Save.enabled = True
            return
            
        if not self.text_area_work_done.text and self.cmbWorkflow.selected_value != "Confirm Quote":
            Notification("Sorry, please enter the work done to proceed.", title="Blank Field(s) Found", style="warning", timeout=3).show()
            self.text_area_work_done.focus()
            self.btn_Save.enabled = True
            return
            
        jobCardID = self.cmbJobCardRef.selected_value['ID']
        status = self.cmbWorkflow.selected_value  
        workDone = self.text_area_work_done.text

        if status == "Confirm Quote":
            anvil.server.call_s('updateJobCardStatus', jobCardID, status)
            Notification("Job reverted back to Confirm Quote", title="Success", style="success", timeout=3).show()
        else:   
            anvil.server.call_s('updateJobCardStatus', jobCardID, status)
            anvil.server.call("saveWorkDoneInJobCard", jobCardID, workDone)
            Notification("Service saved successfully", title="Success", style="success", timeout=3).show()
        # Close Form
        self._saved = True
        self.btn_Close_click()

    def btn_Close_click(self, **event_args):
        """This method is called when the button is clicked"""
        result = "updated" if getattr(self, "_saved", False) else False
        self.raise_event("x-close-alert", value=result)
        if not getattr(self, "_from_workflow", False) and getattr(self, "_saved", False):
            open_form = get_open_form()
            if open_form and hasattr(open_form, "btn_Workflow_click"):
                open_form.btn_Workflow_click()
