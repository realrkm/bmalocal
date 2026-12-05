from ._anvil_designer import StockBalanceTemplate
from .. import SearchRequest
from anvil import *
import anvil.tables as tables
import anvil.tables.query as q
from anvil.tables import app_tables
import anvil.server
import anvil.users
import anvil.js
from .. import ModGetData


class StockBalance(StockBalanceTemplate):
    def __init__(self, **properties):
        self.init_components(**properties)
        self.data_grid_1.show_page_controls = True
        self._rt_token = None
        self._is_mounted = True
        self.set_event_handler("show", self.form_show)
        self.set_event_handler("hide", self.form_hide)

        cached = getattr(ModGetData, "peekStockBalanceCached", lambda: None)()
        if cached is not None:
            self.repeating_panel_1.items = cached
        else:
            anvil.js.window.setTimeout(self._load_initial_data, 0)

    def _load_initial_data(self):
        if not self._is_mounted:
            return
        with anvil.server.no_loading_indicator:
            if hasattr(ModGetData, "getStockBalanceCached"):
                rows = ModGetData.getStockBalanceCached()
            else:
                rows = anvil.server.call("get_car_parts_summary", "")
        if self._is_mounted:
            self.repeating_panel_1.items = rows

    def _unsubscribe_realtime(self):
        try:
            rt = getattr(anvil.js.window, "bmaRealtime", None)
            if rt and self._rt_token:
                rt.unsubscribe(self._rt_token)
        except Exception:
            pass
        self._rt_token = None

    def form_show(self, **event_args):
        self._is_mounted = True
        self._unsubscribe_realtime()
        try:
            rt = getattr(anvil.js.window, "bmaRealtime", None)
            if rt:
                self._rt_token = rt.subscribe("inventory", self._on_inventory_changed)
        except Exception:
            pass

    def reset_view(self):
        self.text_box_search.text = ""
        cached = getattr(ModGetData, "peekStockBalanceCached", lambda: None)()
        if cached is not None:
            self.repeating_panel_1.items = cached

    def form_hide(self, **event_args):
        self._is_mounted = False
        self._unsubscribe_realtime()

    def _on_inventory_changed(self, evt=None):
        with anvil.server.no_loading_indicator:
            search_text = (self.text_box_search.text or "").strip()
            if search_text:
                self.repeating_panel_1.items = anvil.server.call("get_car_parts_summary", search_text)
            elif hasattr(ModGetData, "getStockBalanceCached"):
                self.repeating_panel_1.items = ModGetData.getStockBalanceCached(force_refresh=True)
            else:
                self.repeating_panel_1.items = anvil.server.call("get_car_parts_summary", "")

    def btn_Search_click(self, **event_args):
        """This method is called when the button is clicked"""
        search_sequence = SearchRequest.begin_search(self, "parts", self.repeating_panel_1)
        search_text = self.text_box_search.text.strip()

        if not search_text:
            alert(
                "Please enter part name or part number to search.",
                title="Missing Part Details",
            )
            self.text_box_search.focus()
            return

        result = anvil.server.call("get_car_parts_summary", search_text)
        if not SearchRequest.is_latest_search(self, "parts", search_sequence):
            return

        if result:
            self.repeating_panel_1.items = ""
            self.repeating_panel_1.items = result
        else:
            Notification("No records found for the entered part detail.", title="Not Found", style="danger", timeout=3).show()

    def btn_Export_click(self, **event_args):
        rows = list(self.repeating_panel_1.items)

        if not rows:
            Notification("No data to export.", style="warning", timeout=3).show()
            return

        excel_file = anvil.server.call("export_stock_balance", rows)
        anvil.media.download(excel_file)

   