from ._anvil_designer import MissingSellingPriceTemplate
from .. import SearchRequest
from anvil import *
import anvil.tables as tables
import anvil.tables.query as q
from anvil.tables import app_tables
import anvil.server
import anvil.users
import anvil.js

class MissingSellingPrice(MissingSellingPriceTemplate):
    def __init__(self, **properties):
        # Set Form properties and Data Bindings.
        self.init_components(**properties)

        # Any code you write here will run before the form opens.
        anvil.js.call('replaceBanner')
        
        self.repeating_panel_1.items = anvil.server.call("missing_selling_prices")
        self.repeating_panel_1.set_event_handler('x-close-alert', self.btn_Close_click)
        
    def btn_Search_click(self, **event_args):
        """This method is called when the button is clicked"""
        search_sequence = SearchRequest.begin_search(self, "parts", self.repeating_panel_1)
        search_text = self.text_box_search.text.strip()

        if not search_text:
            Notification("Please enter part name or part number to search.", title="Missing Part Details", style="danger", timeout=3).show()
            self.text_box_search.focus()
            return

        result = anvil.server.call(
            "missing_selling_prices", search_text)
        if not SearchRequest.is_latest_search(self, "parts", search_sequence):
            return

        if result:
            # Clear drop down
            self.repeating_panel_1.items = ""
            self.repeating_panel_1.items = result
        else:
            Notification("No records found for the entered part detail.", title="Not Found", style="danger", timeout=3).show()
            
    def btn_Close_click(self, **event_args):
        """This method is called when the button is clicked"""
        self.raise_event('x-close-alert', value = True)

    def btn_Export_click(self, **event_args):
        rows = list(self.repeating_panel_1.items)

        if not rows:
            Notification("No data to export.", style="warning", timeout=3).show()
            return

        excel_file = anvil.server.call("export_missing_selling_prices", rows)
        anvil.media.download(excel_file)
