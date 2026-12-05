from ._anvil_designer import MapBarCodePartNoTemplate
from .. import SearchRequest
from anvil import *
import anvil.tables as tables
import anvil.tables.query as q
from anvil.tables import app_tables
import anvil.server
import anvil.users
from ..AddNewParts import AddNewParts


class MapBarCodePartNo(MapBarCodePartNoTemplate):
    def __init__(self, barcode_or_partno, **properties):
        # Set Form properties and Data Bindings.
        self.init_components(**properties)
    
        # Any code you write here will run before the form opens.
        self.txt_BarCode.text = barcode_or_partno
                
    def refresh(self, **event_args):
        self.set_event_handler("x-refresh", self.refresh)
        
    def btn_Close_click(self, **event_args):
        """This method is called when the button is clicked"""
        self.raise_event('x-close-alert', value = True)

    def btn_AddNewPart_click(self, **event_args):
        """This method is called when the button is clicked"""
        alert(content=AddNewParts(isPopup=True),buttons=[], dismissible=True, large=True)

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
        result = anvil.server.call_s("getCarPartNumberWithID", self.drop_down_selectPart.selected_value)
        self.lbl_PartNumber.text = result[0]["PartNo"]
        self.refresh()
        
    def btn_Save_click(self, **event_args):
        """This method is called when the button is clicked"""
        barcode = self.txt_BarCode.text.strip()
        partNo = self.lbl_PartNumber.text.strip()

        if not barcode:
            Notification("Sorry, please enter barcode / partno details", style="warning", timeout=3).show()
            self.txt_BarCode.focus()
            return

        if not partNo:
            Notification("Sorry, please select partno details", style="warning", timeout=3).show()
            self.text_box_searchPartNo.focus()
            return

        result = anvil.server.call("saveBarcodePartNo", barcode,partNo)
        
        # Handle structured response
        if result["success"]:
            alert(result["message"], title="Success", large=False)
            self.btn_Close_click()
        else:
            alert(result["message"], title="Error", large=False)

        


