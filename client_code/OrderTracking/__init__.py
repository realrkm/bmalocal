from ._anvil_designer import OrderTrackingTemplate
from .. import SearchRequest
from anvil import *
import anvil.server
import anvil.users
import anvil.tables as tables
import anvil.tables.query as q
from anvil.tables import app_tables


class OrderTracking(OrderTrackingTemplate):
    def __init__(self, **properties):
        # Set Form properties and Data Bindings.
        self.init_components(**properties)

        # Any code you write here will run before the form opens.
        
    def refresh(self, **event_args):
        self.set_event_handler("x-refresh", self.refresh)
        
    def btn_SearchClient_click(self, **event_args):
        """This method is called when the button is clicked"""
        search_sequence = SearchRequest.begin_search(self, "client", self.drop_down_selectrole)
        search_term = self.txt_ClientDetails.text.strip()
        
        # 1. No filters selected
        if not search_term:
            Notification("Sorry, please enter client details to proceed.", title="Blank Field(s) Found", style="warning", timeout=3).show()
            return
        else:
            clientdetails = anvil.server.call('getClientNameAndPhoneNumber', search_term)
            if not SearchRequest.is_latest_search(self, "client", search_sequence):
                return
        
        if clientdetails:
            self.drop_down_selectrole.items = clientdetails
        else:
            Notification("No records found for the entered keyword and or part name.", title="Not Found", style="danger", timeout=3).show()

    def btn_SearchParts_click(self, **event_args):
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
        self.lbl_ID.text = self.drop_down_selectPart.selected_value
        details = anvil.server.call_s("get_part_edit_details", self.lbl_ID.text)
        if not details:
            return
        self.lbl_PartNumber.text = details["part_no"]
        self.lbl_PartName.text = details["part_name"]
        
        #Add Selected Part Number in flow panle as a link.
        l = Link(text=self.lbl_PartNumber.text)
        l.icon="fa:times"
        l.icon_align="left"
        l.background="#eee"
        l.role="flowPanelLinks"
        l.border="1px solid #888"
        l.set_event_handler("click",self.remove_link)
        self.flow_panel_partNumber.add_component(l)

    def remove_link(self,**event_args):
        event_args['sender'].remove_from_parent()

    def btn_AddOrder_click(self, **event_args):
        """This method is called when the button is clicked"""
        if not self.drop_down_selectPart.selected_value:
            Notification("Sorry, please select car part to proceed.", title="Blank Field(s) Found", style="warning", timeout=3).show()
            self.drop_down_selectPart.focus()
            return
        if not self.txt_Quantity.text:
            Notification("Sorry, please enter quantity to proceed.", title="Blank Field(s) Found", style="warning", timeout=3).show()
            self.txt_Quantity.focus()
            return
        if not self.drop_down_brand.selected_value:
            Notification("Sorry, please select car part brand to proceed.", title="Blank Field(s) Found", style="warning", timeout=3).show()
            self.drop_down_brand.focus()
            return

        #Generate partNumbers joined with a slash (/)
        partNumbers = self.flow_panel_partNumber.get_components()
        numbers = [l.text for l in partNumbers]
        joinedNumbers = " / ".join(numbers)

        #Generate brands joined with a slash (/)
        selectedBrands = self.flow_panel_brand.get_components()
        brandNames = [l.text for l in selectedBrands]
        joinedBrands = " / ".join(brandNames)
        
        #Populate data grid with assigned parts
        new_part = {
            "Name": self.lbl_PartName.text,
            "Part_No": joinedNumbers,
            "Quantity": self.txt_Quantity.text,
            "Brand": joinedBrands,
            "Status": "Pending"
        }

        # Append to the repeating panel's items
        current_items = self.repeating_panel_1.items
        if not isinstance(current_items, list):
            current_items = []
        updated_items = current_items + [new_part]
        self.repeating_panel_1.items = updated_items
        self.refresh()

        #Clear selected items
        self.text_box_searchPartNo.text = ""
        self.drop_down_selectPart.items = []
        self.flow_panel_partNumber.clear()
        self.txt_Quantity.text =""
        self.drop_down_brand.selected_value = None
        self.flow_panel_brand.clear()
        

    def btn_SaveAndNew_click(self, **event_args):
        """This method is called when the button is clicked"""
        self.btn_SaveAndNew.enabled = False #Prevent multiple clicks

        if not self.drop_down_selectrole.selected_value:
            Notification("Sorry, please select client to proceed.", title="Blank Field(s) Found", style="warning", timeout=3).show()
            self.txt_ClientDetails.focus()
            self.btn_SaveAndNew.enabled = True
            return

        if not self.date_picker_1.date:
            Notification("Sorry, please select date to proceed.", title="Blank Field(s) Found", style="warning", timeout=3).show()
            self.date_picker_1.focus()
            self.btn_SaveAndNew.enabled = True
            return

        rows = self.repeating_panel_1.items or []

        if not rows:
            Notification("Sorry, please assign parts to proceed.", title="Missing Assigned Parts", style="warning", timeout=3).show()
            self.btn_SaveAndNew.enabled = True
            return


        orderDate= self.date_picker_1.date
        clientID=self.drop_down_selectrole.selected_value
        

        for row in rows:
            name= row['Name']
            number = row.get('Part_No', "")
            quantity = None if row.get('Quantity') is None else float(row['Quantity'])
            brand=row['Brand']
            status = row["Status"]
            anvil.server.call('saveImportOrderTracking', orderDate, clientID, name, number, quantity, brand, status)

        Notification("Import order saved successfully.", title="Success", style="success", timeout=3).show()
        self.clearForm()
        self.refresh()
        self.btn_SaveAndNew.enabled = True


    def clearForm(self, **event_args):
        self.txt_ClientDetails.text = ""
        self.drop_down_selectrole.items=[]
        self.drop_down_selectrole.selected_value = None
        self.date_picker_1.date=None
        self.text_box_searchPartNo.text =""
        self.drop_down_selectPart.items=[]
        self.drop_down_selectPart.selected_value = None
        self.flow_panel_partNumber.clear()
        self.lbl_ID.text=""
        self.lbl_PartName.text=""
        self.lbl_PartNumber.text=""
        self.txt_Quantity.text=""
        self.drop_down_brand.items = []
        self.drop_down_brand.selected_value = None
        self.flow_panel_brand.clear()
        self.repeating_panel_1.items=[]

    def btn_UpdateOrderTracking_click(self, **event_args):
        """This method is called when the button is clicked"""
        from ..UpdateOrderTracking import UpdateOrderTracking
        alert(content=UpdateOrderTracking(), dismissible=False, large=True, buttons=[])

    def btn_OrderReport_click(self, **event_args):
        """This method is called when the button is clicked"""
        from ..ViewImportOrderReport import ViewImportOrderReport
        alert(content=ViewImportOrderReport(), dismissible=False, large=True, buttons=[])

    def drop_down_brand_change(self, **event_args):
        """This method is called when an item is selected"""
        #Add Selected Part Number in flow panle as a link.
        l = Link(text=self.drop_down_brand.selected_value)
        l.icon="fa:times"
        l.icon_align="left"
        l.background="#eee"
        l.role="flowPanelLinks"
        l.border="1px solid #888"
        l.set_event_handler("click",self.remove_link)
        self.flow_panel_brand.add_component(l)
        
        