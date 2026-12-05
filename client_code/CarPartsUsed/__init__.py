from ._anvil_designer import CarPartsUsedTemplate
from .. import SearchRequest
from anvil import *
import anvil.server
import anvil.users
import anvil.tables as tables
import anvil.tables.query as q
from anvil.tables import app_tables
import anvil.js


class CarPartsUsed(CarPartsUsedTemplate):
    def __init__(self, **properties):
        # Set Form properties and Data Bindings.
        self.init_components(**properties)

        # Any code you write here will run before the form opens.
        anvil.js.call('replaceBanner')
        self._rt_tokens = []
        self.set_event_handler("show", self.form_show)
        self.set_event_handler("hide", self.form_hide)

    def _unsubscribe_realtime(self):
        try:
            rt = getattr(anvil.js.window, "bmaRealtime", None)
            if rt:
                for tok in self._rt_tokens:
                    rt.unsubscribe(tok)
        except Exception:
            pass
        self._rt_tokens = []

    def form_show(self, **event_args):
        self._unsubscribe_realtime()
        try:
            rt = getattr(anvil.js.window, "bmaRealtime", None)
            if rt:
                self._rt_tokens = [
                    rt.subscribe("inventory", self._on_data_changed),
                    rt.subscribe("jobcards", self._on_data_changed),
                ]
        except Exception:
            pass

    def reset_view(self):
        self.txtJobCardRef.text = ""
        self.drop_down_JobCardRefDetails.items = []
        self.drop_down_JobCardRefDetails.selected_value = None
        self.txtSearchPart.text = ""
        self.repeating_panel_1.items = []

    def form_hide(self, **event_args):
        self._unsubscribe_realtime()

    def _on_data_changed(self, evt=None):
        with anvil.server.no_loading_indicator:
            if self.drop_down_JobCardRefDetails.selected_value:
                self.repeating_panel_1.items = anvil.server.call_s(
                    "get_car_parts_used", self.drop_down_JobCardRefDetails.selected_value
                )
            elif (self.txtSearchPart.text or "").strip():
                self.repeating_panel_1.items = anvil.server.call_s(
                    "get_job_card_from_car_parts_used", self.txtSearchPart.text.strip()
                )
        
    def btn_SearchCustomer_click(self, **event_args):
        """This method is called when the text in this text box is edited"""
        search_sequence = SearchRequest.begin_search(self, "jobcard", self.drop_down_JobCardRefDetails)
        if self.txtJobCardRef.text:
            search_value = self.txtJobCardRef.text.strip()
            result = anvil.server.call("getJobCardDetailsWithNameSearch", search_value)
            if not SearchRequest.is_latest_search(self, "jobcard", search_sequence):
                return
            # Clear drop down
            self.drop_down_JobCardRefDetails.items = ""

            self.drop_down_JobCardRefDetails.items = result
        else:
            Notification("Please enter job card ref to proceed.", title="Blank Field(s) Found", style="warning", timeout=3).show()
            self.txtJobCardRef.focus()

    def drop_down_JobCardRefDetails_change(self, **event_args):
        """This method is called when an item is selected"""
        if self.drop_down_JobCardRefDetails.selected_value:
            result = anvil.server.call_s('get_car_parts_used', self.drop_down_JobCardRefDetails.selected_value)
            self.repeating_panel_1.items = result

        else:
            Notification("Please enter job card ref to procced.", title="Blank Field(s) Found", style="warning", timeout=3).show()
            self.drop_down_JobCardRefDetails.focus()

    def btn_SearchPart_click(self, **event_args):
        """This method is called when the button is clicked"""
        search_sequence = SearchRequest.begin_search(self, "part", self.repeating_panel_1)
        if self.txtSearchPart.text:
            result = anvil.server.call('get_job_card_from_car_parts_used', self.txtSearchPart.text.strip())
            if not SearchRequest.is_latest_search(self, "part", search_sequence):
                return
            self.repeating_panel_1.items = result
           
        else:
            Notification("Please enter part number to procced.", title="Blank Field(s) Found", style="warning", timeout=3).show()
            self.txtSearchPart.focus()

