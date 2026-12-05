from ._anvil_designer import UpdatePricingAmountTemplate
from .. import SearchRequest
from anvil import *
import anvil.tables as tables
import anvil.tables.query as q
from anvil.tables import app_tables
import anvil.server
import anvil.users
from ..AddLocation import AddLocation
from ..AddSupplier import AddSupplier
import anvil.js
from .. import ModGetData


class UpdatePricingAmount(UpdatePricingAmountTemplate):
    def __init__(self, partno,  **properties):
        # Set Form properties and Data Bindings.
        self.init_components(**properties)

        # Any code you write here will run before the form opens.
        anvil.js.call("replaceBanner")
        lookups = ModGetData.getLocationAndSupplier()
        self.drop_down_location.items = lookups.get("locations", [])
        self.drop_down_supplier.items = lookups.get("suppliers", [])
        self.text_box_searchPartNo.text = partno
        self.btn_Search_click()
       

    def btn_Search_click(self, **event_args):
        """This method is called when the text in this text box is edited"""
        search_sequence = SearchRequest.begin_search(self, "part", self.drop_down_selectPart)
        search_value = self.text_box_searchPartNo.text.strip()

        if not search_value:
            alert(
                "Please enter part name or part no. to proceed.",
                title="Blank Field(s) Found",
                large=False,
            )
            self.text_box_searchPartNo.focus()
            return

        result = anvil.server.call("getCarPartNameAndNumber", search_value)
        if not SearchRequest.is_latest_search(self, "part", search_sequence):
            return

        # Clear drop down
        self.drop_down_selectPart.items = ""

        if result:
            self.drop_down_selectPart.items = result
        else:
            Notification("No records found for the entered part detail.", title="Not Found", style="danger", timeout=3).show()

    def drop_down_selectPart_change(self, **event_args):
        """This method is called when an item is selected"""
        self.lbl_ID.text = self.drop_down_selectPart.selected_value
        details = anvil.server.call("get_part_edit_details", self.lbl_ID.text)
        if not details or not details.get("stock_part"):
            return
        self.lbl_PartNumber.text = details["part_no"]
        stockParts = details["stock_part"]
        self.lbl_SupplierId.text = stockParts["CarPartsSupplierID"]
        sellingDetails = details.get("selling_details")

        # Populate form
        self.date_picker_purchase.date = stockParts["Date"]
        self.txtPartName.text = stockParts["Name"]
        self.txtPartNumber.text = stockParts["PartNo"]

        self.drop_down_location.selected_value = stockParts["Location"]
        self.drop_down_supplier.selected_value = stockParts["CarPartsSupplierID"]

        self.txtNoOfUnits.text = stockParts["NoOfUnits"]
        self.txtBuyingPrice.text = stockParts["UnitCost"]

        if sellingDetails is not None:
            self.txtSellingPrice.text = sellingDetails["Amount"]
            self.txtSellingDiscountedPrice.text = sellingDetails["SaleDiscount"]
        elif sellingDetails is None:
            self.txtSellingPrice.text = 0
            self.txtSellingDiscountedPrice.text = 0

        self.txtReorderLevel.text = stockParts["OrderLevel"]

    def btn_Update_click(self, **event_args):
        """This method is called when the button is clicked"""
        self.btn_Update.enabled = False
        purchaseDate = self.date_picker_purchase.date
        partName = self.txtPartName.text
        partNumber = self.txtPartNumber.text
        locationID = self.drop_down_location.selected_value
        supplierID = self.drop_down_supplier.selected_value
        units = self.txtNoOfUnits.text
        buyingPrice = self.txtBuyingPrice.text
        sellingPrice = self.txtSellingPrice.text
        discountPrice = self.txtSellingDiscountedPrice.text
        reorderLevel = self.txtReorderLevel.text

        if not purchaseDate:
            alert(
                "Sorry, please enter purchase date",
                title="Blank Field(s) Found",
                large=False,
            )
            self.date_picker_purchase.focus()
            self.btn_Update.enabled = True
            return

        if not partName:
            alert(
                "Sorry, please enter car part name to proceed",
                title="Blank Field(s) Found",
                large=False,
            )
            self.txtPartName.focus()
            self.btn_Update.enabled = True
            return

        if not partNumber:
            alert(
                "Sorry, please enter car part number to proceed",
                title="Blank Field(s) Found",
                large=False,
            )
            self.txtPartNumber.focus()
            self.btn_Update.enabled = True
            return

        if not locationID:
            alert(
                "Sorry, please select storage location to proceed",
                title="Blank Field(s) Found",
                large=False,
            )
            self.drop_down_location.focus()
            self.btn_Update.enabled = True
            return

        if not supplierID:
            alert(
                "Sorry, please select supplier to proceed",
                title="Blank Field(s) Found",
                large=False,
            )
            self.drop_down_supplier.focus()
            self.btn_Update.enabled = True
            return

        if not units:
            alert(
                "Sorry, please enter number of units to proceed",
                title="Blank Field(s) Found",
                large=False,
            )
            self.txtNoOfUnits.focus()
            self.btn_Update.enabled = True
            return

        if not buyingPrice:
            alert(
                "Sorry, please enter buying price to proceed",
                title="Blank Field(s) Found",
                large=False,
            )
            self.txtBuyingPrice.focus()
            self.btn_Update.enabled = True
            return

        if not sellingPrice:
            alert(
                "Sorry, please enter selling price to proceed",
                title="Blank Field(s) Found",
                large=False,
            )
            self.txtSellingPrice.focus()
            self.btn_Update.enabled = True
            return

        if not reorderLevel:
            alert(
                "Sorry, please enter reorder level to proceed",
                title="Blank Field(s) Found",
                large=False,
            )
            self.txtReorderLevel.focus()
            self.btn_Update.enabled = True
            return

        anvil.server.call_s(
            "updateNewParts",
            purchaseDate,
            partName,
            partNumber,
            locationID,
            supplierID,
            units,
            buyingPrice,
            sellingPrice,
            discountPrice,
            reorderLevel,
            self.lbl_ID.text,
            self.lbl_SupplierId.text,
        )
        Notification("Part Updated Successfully", title="Success", style="success", timeout=3).show()
        self.btn_Close_click()

    def btn_Close_click(self, **event_args):
        """This method is called when the button is clicked"""
        self.raise_event("x-close-alert", value=True)
