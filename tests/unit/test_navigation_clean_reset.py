import importlib
import sys
import types
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest


def _module(name, **attributes):
    module = types.ModuleType(name)
    for key, value in attributes.items():
        setattr(module, key, value)
    return module


def test_contacts_hub_resets_dirty_subform_and_returns_to_default_tab_on_leave(monkeypatch):
    timeouts = []

    class StubSubform:
        def __init__(self, tab):
            self.tab = tab
            self.draft_text = ""
            self.reset_calls = 0

        def reset_view(self):
            self.draft_text = ""
            self.reset_calls += 1

    client_cls = MagicMock(side_effect=lambda: StubSubform("CLIENTS"))
    tech_cls = MagicMock(side_effect=lambda: StubSubform("TECHNICIANS"))
    staff_cls = MagicMock(side_effect=lambda: StubSubform("STAFF"))

    button_type = type("Button", (), {})
    anvil = _module("anvil", Button=button_type)
    anvil.__path__ = []
    anvil_tables = _module("anvil.tables", app_tables=MagicMock())
    anvil_tables.__path__ = []
    anvil_server = _module("anvil.server", call=MagicMock(), call_s=MagicMock(), no_loading_indicator=nullcontext())
    anvil_users = _module("anvil.users")
    anvil_js = _module(
        "anvil.js",
        call=MagicMock(),
        get_dom_node=MagicMock(return_value=SimpleNamespace(addEventListener=MagicMock())),
        window=SimpleNamespace(setTimeout=lambda fn, _ms=0: timeouts.append(fn), bmaRealtime=None),
    )
    anvil.tables = anvil_tables
    anvil.server = anvil_server
    anvil.users = anvil_users
    anvil.js = anvil_js

    def _btn(text):
        b = button_type()
        b.text = text
        b.visible = True
        b.enabled = True
        b.background = "#0056D6"
        b.foreground = "white"
        return b

    class FakeContactsTemplate:
        def init_components(self, **_kw):
            self.btn_Client = _btn("CLIENTS")
            self.btn_Technician = _btn("TECHNICIANS")
            self.btn_Staff = _btn("STAFF")
            self.card_1 = SimpleNamespace(get_components=lambda: [self.btn_Client, self.btn_Technician, self.btn_Staff])
            self._mounted = []
            self.card_2 = SimpleNamespace(
                clear=self._mounted.clear,
                add_component=lambda c, **_k: self._mounted.append(c),
                get_components=lambda: list(self._mounted),
            )

        def set_event_handler(self, *_a, **_kw):
            pass

    mod_get_data = _module("client_code.ModGetData", warmContactsCaches=MagicMock())
    stubs = {
        "anvil": anvil,
        "anvil.tables": anvil_tables,
        "anvil.tables.query": _module("anvil.tables.query"),
        "anvil.server": anvil_server,
        "anvil.users": anvil_users,
        "anvil.js": anvil_js,
        "client_code.ModGetData": mod_get_data,
        "client_code.Client": _module("client_code.Client", Client=client_cls),
        "client_code.Tehnicians": _module("client_code.Tehnicians", Tehnicians=tech_cls),
        "client_code.Staffs": _module("client_code.Staffs", Staffs=staff_cls),
        "client_code.Contacts._anvil_designer": _module(
            "client_code.Contacts._anvil_designer",
            ContactsTemplate=FakeContactsTemplate,
        ),
    }
    monkeypatch.delitem(sys.modules, "client_code.Contacts", raising=False)
    for name, mod in stubs.items():
        monkeypatch.setitem(sys.modules, name, mod)
    import client_code
    monkeypatch.setattr(client_code, "ModGetData", mod_get_data, raising=False)

    contacts_mod = importlib.import_module("client_code.Contacts")
    try:
        perms = {"CONTACT": {"main": True, "subs": {"Clients": True, "Technicians": True, "Staff": True}}}
        form = contacts_mod.Contacts(perms)
        form.form_show()
        while timeouts:
            timeouts.pop(0)()

        # 1. User types unsaved text in CLIENTS, then switches to STAFF
        clients_sub = form._subforms["CLIENTS"]
        clients_sub.draft_text = "UNSAVED CLIENT NAME"
        form.btn_Staff_click()
        assert form.card_2.get_components()[-1].tab == "STAFF"
        # Leaving CLIENTS cleared its draft text WITHOUT reconstructing Client()!
        assert clients_sub.draft_text == ""
        assert client_cls.call_count == 1

        # 2. User types unsaved text in STAFF, then navigates away from Contacts (form_hide / reset_view)
        staff_sub = form._subforms["STAFF"]
        staff_sub.draft_text = "UNSAVED STAFF PHONE"
        form.form_hide()
        form.form_show()

        # Returning to Contacts opens default CLIENTS tab cleanly with ZERO component rebuilds!
        assert staff_sub.draft_text == ""
        assert form.card_2.get_components()[-1].tab == "CLIENTS"
        assert client_cls.call_count == 1
        assert tech_cls.call_count == 1
        assert staff_cls.call_count == 1
    finally:
        sys.modules.pop("client_code.Contacts", None)


def test_report_hub_resets_selection_search_bar_and_nested_subforms_on_leave(monkeypatch):
    timeouts = []

    def _make_stub_report(label):
        def _factory(*_a, **_kw):
            state = SimpleNamespace(label=label, dirty=False)
            state.reset_view = lambda: setattr(state, "dirty", False)
            state.set_filter = lambda val: setattr(state, "dirty", val is not None)
            return state
        return MagicMock(side_effect=_factory)

    report_factories = {
        name: _make_stub_report(lbl)
        for name, lbl in (
            ("ClientContactReport", "Clients"),
            ("CarDetailsReport", "Car Details"),
            ("TechnicianJobCardDetails", "Technicians"),
            ("StaffDetailsReport", "Staffs"),
            ("InventoryReport", "Inventory"),
            ("PeriodicQuoteVsInvoice", "Periodic Quote And Invoice"),
            ("PeriodicPayment", "Periodic Payment Details"),
            ("MonthlyPerformanceSchedule", "Monthly Performance Schedule"),
            ("ServiceHistory", "Service History"),
        )
    }

    anvil = _module("anvil", Notification=MagicMock())
    anvil.__path__ = []
    anvil_tables = _module("anvil.tables", app_tables=MagicMock())
    anvil_tables.__path__ = []
    anvil_server = _module("anvil.server", call=MagicMock(), call_s=MagicMock(), no_loading_indicator=nullcontext())
    anvil_js = _module(
        "anvil.js",
        call=MagicMock(),
        get_dom_node=MagicMock(return_value=SimpleNamespace(addEventListener=MagicMock())),
        window=SimpleNamespace(setTimeout=lambda fn, _ms=0: timeouts.append(fn), bmaRealtime=None),
    )
    anvil.tables = anvil_tables
    anvil.server = anvil_server
    anvil.js = anvil_js

    class FakeReportTemplate:
        def init_components(self, **_kw):
            self.card_panel = SimpleNamespace(
                components=[],
                visible=False,
                clear=lambda: self.card_panel.components.clear(),
                add_component=lambda c, **_k: self.card_panel.components.append(c),
            )
            self.cmbReport = SimpleNamespace(items=[], selected_value=None, focus=lambda: None)
            self.search_keyword_1 = SimpleNamespace(
                text_box_search=SimpleNamespace(visible=False, text="", placeholder="", focus=lambda: None),
                repeating_panel_results=SimpleNamespace(visible=False, items=[]),
                selected_result=None,
                set_event_handler=lambda *_a, **_k: None,
            )

        def set_event_handler(self, *_a, **_kw):
            pass

    mod_get_data = _module("client_code.ModGetData", warmReportsCaches=MagicMock())
    stubs = {
        "anvil": anvil,
        "anvil.tables": anvil_tables,
        "anvil.tables.query": _module("anvil.tables.query"),
        "anvil.server": anvil_server,
        "anvil.js": anvil_js,
        "client_code.ModGetData": mod_get_data,
        "client_code.Report._anvil_designer": _module(
            "client_code.Report._anvil_designer",
            ReportTemplate=FakeReportTemplate,
        ),
    }
    for cls_name, factory in report_factories.items():
        stubs[f"client_code.{cls_name}"] = _module(f"client_code.{cls_name}", **{cls_name: factory})

    monkeypatch.delitem(sys.modules, "client_code.Report", raising=False)
    for name, mod in stubs.items():
        monkeypatch.setitem(sys.modules, name, mod)
    import client_code
    monkeypatch.setattr(client_code, "ModGetData", mod_get_data, raising=False)

    report_mod = importlib.import_module("client_code.Report")
    try:
        perms = {"REPORTS": {"main": True, "subs": {"Client Report": True, "Inventory Report": True}}}
        form = report_mod.Report(perms)
        form.form_show()
        while timeouts:
            timeouts.pop(0)()

        # Select Clients report and enter search filter text
        form.cmbReport.selected_value = "Clients"
        form.cmbReport_change()
        form.search_keyword_1.text_box_search.text = "Alice"
        clients_rep = form._subforms["Clients"]
        clients_rep.dirty = True
        assert form.card_panel.visible is True

        # Navigate away from Report -> resets combobox, hides card_panel & search bar, resets child, 0 rebuilds!
        form.form_hide()
        assert form.cmbReport.selected_value is None
        assert form.card_panel.visible is False
        assert form.card_panel.components == []
        assert form.search_keyword_1.text_box_search.text == ""
        assert form.search_keyword_1.text_box_search.visible is False
        assert clients_rep.dirty is False
        assert report_factories["ClientContactReport"].call_count == 1
    finally:
        sys.modules.pop("client_code.Report", None)


@pytest.mark.parametrize(
    "module_name,template_name",
    [
        ("ProgressTracker", "ProgressTrackerTemplate"),
        ("ProgressTrackerMobileView", "ProgressTrackerMobileViewTemplate"),
    ],
)
def test_progress_tracker_resets_ui_on_leave_while_preserving_lru_data_cache(
    monkeypatch, module_name, template_name
):
    server_call = MagicMock()
    server_call_s = MagicMock()
    anvil = _module("anvil", Notification=MagicMock(), alert=MagicMock())
    anvil.__path__ = []
    anvil_tables = _module("anvil.tables", app_tables=MagicMock())
    anvil_tables.__path__ = []
    anvil_server = _module("anvil.server", call=server_call, call_s=server_call_s, no_loading_indicator=nullcontext())
    anvil_users = _module("anvil.users")
    anvil_js = _module(
        "anvil.js",
        call=MagicMock(),
        get_dom_node=MagicMock(return_value=SimpleNamespace(addEventListener=MagicMock())),
        window=SimpleNamespace(setTimeout=MagicMock(), bmaRealtime=None, Image=None),
    )
    anvil.tables = anvil_tables
    anvil.server = anvil_server
    anvil.users = anvil_users
    anvil.js = anvil_js

    cached_index = [{"id": 42, "label": "Alice Doe - JC-0042", "ref_low": "jc-0042", "name_low": "alice doe"}]
    mod_get_data = _module(
        "client_code.ModGetData",
        peekTrackerSearchIndexCached=lambda: cached_index,
        warmTrackerSearchIndex=MagicMock(return_value=cached_index),
    )

    class FakeTrackerTemplate:
        def init_components(self, **_kw):
            self.timer_update = SimpleNamespace(interval=0, enabled=False)
            self.txtJobCardRef = SimpleNamespace(text="", focus=MagicMock(), set_event_handler=MagicMock())
            self.drop_down_JobCardRefDetails = SimpleNamespace(items=[], selected_value=None, focus=MagicMock())
            self.btn_SearchCustomer = SimpleNamespace()
            self.btn_JobCard = SimpleNamespace(enabled=True)
            self.btn_Defects = SimpleNamespace(enabled=True)
            self.btn_Quotation = SimpleNamespace(enabled=True)
            self.btn_Confirmed = SimpleNamespace(enabled=True)
            self.btn_Invoice = SimpleNamespace(enabled=True)
            self.btn_Payment = SimpleNamespace(enabled=True)
            self.label_MakeAndModel = SimpleNamespace(text="")
            self.label_Mileage = SimpleNamespace(text="")
            self.label_RegNo = SimpleNamespace(text="")
            self.label_date_received = SimpleNamespace(text="")
            self.label_Owner = SimpleNamespace(text="")
            self.label_Phone = SimpleNamespace(text="")
            self.label_Due = SimpleNamespace(text="")
            self.label_Paid = SimpleNamespace(text="")
            self.label_Balance = SimpleNamespace(text="")
            self.label_Discount = SimpleNamespace(text="")
            self.text_area_1 = SimpleNamespace(text="", visible=False)
            for lbl_attr in (
                "label_checked_in", "label_create_quote", "label_confirm_quote",
                "label_in_service", "label_verify_task", "label_issue_invoice",
                "label_cancelled", "label_payment_due", "label_payment_done", "label_completed",
            ):
                setattr(self, lbl_attr, SimpleNamespace(background="white", foreground="black"))

        def set_event_handler(self, *_a, **_kw):
            pass

    stubs = {
        "anvil": anvil,
        "anvil.tables": anvil_tables,
        "anvil.tables.query": _module("anvil.tables.query"),
        "anvil.server": anvil_server,
        "anvil.users": anvil_users,
        "anvil.js": anvil_js,
        "client_code.ModGetData": mod_get_data,
        f"client_code.{module_name}._anvil_designer": _module(
            f"client_code.{module_name}._anvil_designer",
            **{template_name: FakeTrackerTemplate},
        ),
    }
    for sub_mod, cls_name in (
        ("JobCardForm", "JobCardForm"),
        ("DefectsForm", "DefectsForm"),
        ("QuoteForm", "QuoteForm"),
        ("ConfirmForm", "ConfirmForm"),
        ("InvoiceForm", "InvoiceForm"),
        ("PaymentForm", "PaymentForm"),
        ("VehicleInspectionChecklist", "VehicleInspectionChecklist"),
    ):
        stubs[f"client_code.{sub_mod}"] = _module(f"client_code.{sub_mod}", **{cls_name: MagicMock()})

    target = f"client_code.{module_name}"
    monkeypatch.delitem(sys.modules, target, raising=False)
    for name, mod in stubs.items():
        monkeypatch.setitem(sys.modules, name, mod)
    import client_code
    monkeypatch.setattr(client_code, "ModGetData", mod_get_data, raising=False)

    tracker_mod = importlib.import_module(target)
    try:
        form = getattr(tracker_mod, module_name)()
        payload_42 = {
            "job_card": {"ID": 42, "ClientDetails": 10, "RegNo": "KDA 123A", "MakeAndModel": "BMW X5", "Mileage": "85000", "ReceivedDate": "2026-11-01", "Status": "In Service"},
            "client": {"Fullname": "Alice Doe", "Phone": "0711000000"},
            "invoice_status": "Pending",
            "invoice_total": "4,000.00",
            "previous_payment": "1,000.00",
            "cancelled_reason": "",
            "modals": {"jobcard": {"ID": 42}, "defects": None, "quote": [], "confirm": [], "invoice": [], "payment": []},
        }
        form._store_lru_job(42, payload_42, payload_42["modals"], {})
        form.txtJobCardRef.text = "alice"
        form.btn_SearchCustomer_click()
        form.drop_down_JobCardRefDetails.selected_value = 42
        form.drop_down_JobCardRefDetails_change()
        assert form.label_Owner.text == "Alice Doe"
        assert form.label_in_service.background == "black"

        # Navigate away -> UI is 100% clean, while _job_bundles_lru stays warm in RAM!
        form.form_hide()
        assert form.txtJobCardRef.text == ""
        assert form.drop_down_JobCardRefDetails.items == []
        assert form.drop_down_JobCardRefDetails.selected_value is None
        assert form.label_Owner.text == ""
        assert form.label_RegNo.text == ""
        assert form.label_Due.text == ""
        assert form.label_Balance.text == ""
        assert form.label_in_service.background == "white"
        assert 42 in form._job_bundles_lru

        # Returning and selecting job 42 STILL renders in 0 RPCs from preserved LRU!
        form.drop_down_JobCardRefDetails.selected_value = 42
        form.drop_down_JobCardRefDetails_change()
        assert server_call.call_count == 0
        assert form.label_Owner.text == "Alice Doe"
    finally:
        sys.modules.pop(target, None)
