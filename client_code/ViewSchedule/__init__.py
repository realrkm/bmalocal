from ._anvil_designer import ViewScheduleTemplate
from .. import SearchRequest
from anvil import *
import anvil.server
import anvil.users
import anvil.tables as tables
import anvil.tables.query as q
from anvil.tables import app_tables


class ViewSchedule(ViewScheduleTemplate):
    def __init__(self, **properties):
        # Set Form properties and Data Bindings.
        self.init_components(**properties)

        # Any code you write here will run before the form opens.
        self.repeating_panel_1.items = anvil.server.call("get_monthly_schedule_pivot")

    def btn_Search_click(self, **event_args):
        """This method is called when the button is clicked"""
        search_sequence = SearchRequest.begin_search(self, "schedule", self.repeating_panel_1)
        startDate = self.date_picker_start.date
        endDate = self.date_picker_end.date
       
        if startDate is None and endDate is None:
            Notification("Sorry, please enter date period to proceed", title="Blank Field(s) Found", style="warning", timeout=3).show()
            return
        elif startDate is None and endDate:
            Notification("Sorry, please enter start date to proceed", title="Blank Field(s) Found", style="warning", timeout=3).show()
            return
        elif startDate > endDate:
            Notification("Sorry, start date cannot be greater than end date", title="Mismatch Dates", style="warning", timeout=3).show()
            return
        else:
            results = anvil.server.call("get_monthly_schedule_pivot", startDate, endDate)
            if not SearchRequest.is_latest_search(self, "schedule", search_sequence):
                return
            self.repeating_panel_1.items = results

    def btn_Close_click(self, **event_args):
        """This method is called when the button is clicked"""
        self.raise_event("x-close-alert", value=True)

    def btn_Export_click(self, **event_args):
        rows = list(self.repeating_panel_1.items)

        if not rows:
            Notification("No data to export.", style="warning", timeout=3).show()
            return

        excel_file = anvil.server.call("export_monthly_schedule", rows)
        anvil.media.download(excel_file)

