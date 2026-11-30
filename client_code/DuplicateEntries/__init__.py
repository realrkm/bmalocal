from ._anvil_designer import DuplicateEntriesTemplate
from anvil import *
import anvil.server
import anvil.users
import anvil.tables as tables
import anvil.tables.query as q
from anvil.tables import app_tables


class DuplicateEntries(DuplicateEntriesTemplate):
    def __init__(self, valueID, init_data=None, **properties):
        # Set Form properties and Data Bindings.
        self.init_components(**properties)

        if init_data is not None:
            self.repeating_panel_1.items = list(init_data)
        else:
            self.repeating_panel_1.items = anvil.server.call_s("displayDuplicateQuotationEntries", valueID)
