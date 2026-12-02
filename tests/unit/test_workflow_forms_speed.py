import datetime
import importlib
import sys
import types
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

import server_code.BMALocal as bma
from server_code import _common, job_cards, people


def _module(name, **attributes):
    module = types.ModuleType(name)
    for key, value in attributes.items():
        setattr(module, key, value)
    return module


def test_get_workflow_form_bootstrap_and_batch_happy_invalid_and_unauth():
    _common.invalidate_lookup_cache()
    cursor = MagicMock()

    # 1. TECHNICIAN REVIEW (1 base query + 1 staff query cached on subsequent calls)
    cursor.fetchone.side_effect = [
        (42, "JC-0042", "<div>Check brakes</div>", "<p>Pads low</p>", "Checked In", None),
    ]
    cursor.fetchall.side_effect = [
        [("Jane Staff",), ("John Tech",)],
    ]
    with patch.object(job_cards, "_get_current_user"), \
         patch.object(job_cards, "db_cursor") as db_ctx:
        db_ctx.return_value.__enter__.return_value = cursor
        rev = bma.get_workflow_form_bootstrap(42, "TECHNICIAN REVIEW")

    assert db_ctx.call_count == 1
    assert rev["job_ref_items"] == [("JC-0042", {"ID": 42, "JobCardRef": "JC-0042"})]
    assert rev["instructions"] == "Check brakes"
    assert rev["tech_notes"] == "Pads low"
    assert rev["staff_items"] == [("Jane Staff", "Jane Staff"), ("John Tech", "John Tech")]

    # 2. CREATE QUOTE (with 2 duplicate defect rows -> populates BOTH duplicate_entries and Quote fields in 1 cursor!)
    cursor.fetchone.side_effect = [
        (42, "JC-0042", "Check brakes", "Pads low", "Create Quote", None),
    ]
    cursor.fetchall.side_effect = [
        [
            (101, "Pads", "<div>Worn pads</div>", "Pads 4500", "Front Pads", "John Tech"),
            (102, "Discs", "Worn discs", "Discs 8000", "Front Discs", "John Tech"),
        ]
    ]
    with patch.object(job_cards, "_get_current_user"), \
         patch.object(job_cards, "db_cursor") as db_ctx:
        db_ctx.return_value.__enter__.return_value = cursor
        cq = bma.get_workflow_form_bootstrap(42, "CREATE QUOTE")

    assert db_ctx.call_count == 1
    assert cq["duplicate_count"] == 2
    assert len(cq["duplicate_entries"]) == 2
    assert cq["duplicate_entries"][0]["ID"] == 101
    assert cq["defects"] == "Worn pads"
    assert cq["priced_defects"] == "Pads 4500"
    assert cq["requested_parts"] == "Front Pads"

    # 3. CONFIRM QUOTE (falls back to tbl_quotation when tbl_quotationpartsandservicesfeedback is empty)
    cursor.fetchone.side_effect = [
        (42, "JC-0042", "Check brakes", "Pads low", "Confirm Quote", None),
        ("Worn pads", "Pads 4500", "Front Pads"),
    ]
    cursor.fetchall.side_effect = [
        [],  # No feedback rows yet
        [("Brake Pads", "BP-01", 2.0, 4500.0)],  # Populated from tbl_quotation
    ]
    with patch.object(job_cards, "_get_current_user"), \
         patch.object(job_cards, "db_cursor") as db_ctx:
        db_ctx.return_value.__enter__.return_value = cursor
        cf = bma.get_workflow_form_bootstrap(42, "CONFIRM QUOTE")

    assert db_ctx.call_count == 1
    assert cf["assigned_parts"] == [
        {"Name": "Brake Pads", "Number": "BP-01", "Quantity": 2.0, "Amount": "4,500.00"}
    ]

    # 4. IN SERVICE, VERIFY TASK, and ISSUE INVOICE via get_workflow_forms_batch in 1 single DB cursor!
    cursor.fetchone.side_effect = [
        # Job 42: IN SERVICE
        (42, "JC-0042", "Check brakes", "Pads low", "In Service", "John Tech"),
        ("Worn pads", "Front Pads"),
        # Job 43: VERIFY TASK
        (43, "JC-0043", "Oil service", "Done", "Verify Task", None),
        ('{"chk_final": true, "chk_torque": true, "time_start": "2026-11-11T08:00:00", "time_end": "2026-11-11T09:00:00"}', None),
        # Job 44: ISSUE INVOICE
        (44, "JC-0044", "Brakes", "Done", "Issue Invoice", None),
        ("Worn pads", "Front Pads"),
    ]
    cursor.fetchall.side_effect = [
        [("Brake Pads", 2.0)],  # IN SERVICE feedback_items
        [("Brake Pads", "BP-01", 2.0, 4500.0, 77)],  # ISSUE INVOICE assigned_parts with CarPartID=77!
    ]
    with patch.object(job_cards, "_get_current_user"), \
         patch.object(job_cards, "db_cursor") as db_ctx:
        db_ctx.return_value.__enter__.return_value = cursor
        batch = bma.get_workflow_forms_batch([
            {"job_id": 42, "action": "IN SERVICE"},
            {"job_id": 42, "action": "IN SERVICE"},  # Duplicate ignored
            {"job_id": 43, "action": "VERIFY TASK"},
            {"job_id": 44, "action": "ISSUE INVOICE"},
        ])

    assert db_ctx.call_count == 1
    assert set(batch.keys()) == {"42", "43", "44"}
    assert batch["42"]["assigned_technician"] == "John Tech"
    assert batch["42"]["feedback_items"] == [{"Item": "Brake Pads", "Quantity": 2.0}]
    assert batch["43"]["checklist"]["chk_final"] is True
    assert batch["44"]["assigned_parts"][0]["CarPartID"] == 77

    # Invalid inputs rejected
    with patch.object(job_cards, "_get_current_user"):
        with pytest.raises(ValueError, match="Invalid job_id"):
            bma.get_workflow_form_bootstrap(0, "CREATE QUOTE")
        with pytest.raises(ValueError, match="Invalid workflow action"):
            bma.get_workflow_form_bootstrap(42, "UNKNOWN_ACTION")
        with pytest.raises(ValueError, match="list"):
            bma.get_workflow_forms_batch("bad")

    # Unauthenticated callers rejected
    with patch.object(job_cards, "_get_current_user", side_effect=PermissionError("Authentication required")):
        with pytest.raises(PermissionError, match="Authentication required"):
            bma.get_workflow_form_bootstrap(42, "CREATE QUOTE")
        with pytest.raises(PermissionError, match="Authentication required"):
            bma.get_workflow_forms_batch([{"job_id": 42, "action": "CREATE QUOTE"}])

    _common.invalidate_lookup_cache()


def test_all_7_workflow_forms_hydrate_with_zero_rpcs_when_preloaded(monkeypatch):
    server_call = MagicMock()
    server_call_s = MagicMock()
    timeouts = []

    anvil = _module("anvil", Notification=MagicMock(), alert=MagicMock(), get_open_form=MagicMock(), BlobMedia=MagicMock())
    anvil.__path__ = []
    anvil_tables = _module("anvil.tables", app_tables=MagicMock())
    anvil_tables.__path__ = []
    anvil_server = _module("anvil.server", call=server_call, call_s=server_call_s, no_loading_indicator=nullcontext())
    anvil_users = _module("anvil.users")
    anvil_media = _module("anvil.media", download=MagicMock())
    js_window = SimpleNamespace(setTimeout=lambda fn, _ms=0: timeouts.append(fn), window=MagicMock())
    anvil_js = _module("anvil.js", call=MagicMock(), window=js_window)
    anvil.tables = anvil_tables
    anvil.server = anvil_server
    anvil.users = anvil_users
    anvil.media = anvil_media
    anvil.js = anvil_js

    mod_get_data = _module(
        "client_code.ModGetData",
        trackMissingPrice=MagicMock(),
        recordManualPrice=MagicMock(),
        insertMissingSellingPrice=MagicMock(),
    )

    class BaseFormStub:
        def init_components(self, **_kw):
            self.cmbJobCardRef = SimpleNamespace(items=[], selected_value=None, focus=MagicMock())
            self.cmbJobCardID = SimpleNamespace(items=[], selected_value=None, focus=MagicMock())
            self.cmbWorkflow = SimpleNamespace(selected_value=None, focus=MagicMock())
            self.drop_down_staff = SimpleNamespace(items=[], selected_value=None, focus=MagicMock())
            self.txtClientInstructions = SimpleNamespace(text="")
            self.txtTechNotes = SimpleNamespace(text="")
            self.txtDefectsList = SimpleNamespace(text="")
            self.txtPricedDefectsList = SimpleNamespace(text="")
            self.txtRequestedParts = SimpleNamespace(text="")
            self.txtQuoteConfirmationFeedback = SimpleNamespace(text="", focus=MagicMock())
            self.text_box_technician = SimpleNamespace(text="")
            self.text_area_work_done = SimpleNamespace(text="", focus=MagicMock())
            self.text_area_1 = SimpleNamespace(text="", visible=False, focus=MagicMock())
            self.repeating_panel_1 = SimpleNamespace(items=[])
            self.repeating_panel_assigned_parts = SimpleNamespace(items=[])
            self.text_box_searchPartNo = SimpleNamespace(text="", focus=MagicMock())
            self.drop_down_selectPart = SimpleNamespace(items=[], selected_value=None, focus=MagicMock())
            self.lbl_ID = SimpleNamespace(text="")
            self.lbl_PartNumber = SimpleNamespace(text="")
            self.lbl_PartName = SimpleNamespace(text="")
            self.txtQuantity = SimpleNamespace(text="", focus=MagicMock())
            self.txtSellingPrice = SimpleNamespace(text="", focus=MagicMock())
            self.txtServices = SimpleNamespace(text="", focus=MagicMock())
            self.txtAmount = SimpleNamespace(text="", focus=MagicMock())
            self.btn_Save = SimpleNamespace(enabled=True)
            self.Save = SimpleNamespace(enabled=True)
            for chk in ("chk_final", "chk_torque", "chk_road_test", "chk_engine_clean", "chk_old_parts", "chk_invoice_explain"):
                setattr(self, chk, SimpleNamespace(checked=False))
            self.date_picker_next_service = SimpleNamespace(date=None, focus=MagicMock())
            self.txt_next_service_mileage = SimpleNamespace(text="", focus=MagicMock())
            self.date_picker_time_start = SimpleNamespace(date=None, focus=MagicMock())
            self.date_picker_time_end = SimpleNamespace(date=None, focus=MagicMock())
            self.txt_efficiency = SimpleNamespace(text="", focus=MagicMock())
            self.txtRemarks = SimpleNamespace(text="", focus=MagicMock())
            self.lbl_hrs = SimpleNamespace(text="Total hrs: --")

        def set_event_handler(self, *_a, **_kw):
            pass

    form_specs = (
        ("TechnicianDefectsAndRequestedParts", "TechnicianDefectsAndRequestedPartsTemplate"),
        ("Quote", "QuoteTemplate"),
        ("DuplicateEntries", "DuplicateEntriesTemplate"),
        ("ConfirmQuote", "ConfirmQuoteTemplate"),
        ("InServiceForm", "InServiceFormTemplate"),
        ("VerifyTask", "VerifyTaskTemplate"),
        ("Invoice", "InvoiceTemplate"),
    )

    stubs = {
        "anvil": anvil,
        "anvil.tables": anvil_tables,
        "anvil.tables.query": _module("anvil.tables.query"),
        "anvil.server": anvil_server,
        "anvil.users": anvil_users,
        "anvil.media": anvil_media,
        "anvil.js": anvil_js,
        "anvil.js.window": js_window,
        "client_code.ModGetData": mod_get_data,
    }
    for mod_name, tmpl_name in form_specs:
        monkeypatch.delitem(sys.modules, f"client_code.{mod_name}", raising=False)
        stubs[f"client_code.{mod_name}._anvil_designer"] = _module(
            f"client_code.{mod_name}._anvil_designer",
            **{tmpl_name: BaseFormStub},
        )
    for name, mod in stubs.items():
        monkeypatch.setitem(sys.modules, name, mod)
    import client_code
    monkeypatch.setattr(client_code, "ModGetData", mod_get_data, raising=False)

    loaded = {mod_name: importlib.import_module(f"client_code.{mod_name}") for mod_name, _ in form_specs}
    try:
        ref_items = [("JC-0042", {"ID": 42, "JobCardRef": "JC-0042"})]

        # 1. TechnicianDefectsAndRequestedParts
        td = loaded["TechnicianDefectsAndRequestedParts"].TechnicianDefectsAndRequestedParts(
            42,
            init_data={
                "job_ref_items": ref_items,
                "instructions": "Check brakes",
                "tech_notes": "Pads low",
                "staff_items": [("Jane", "Jane")],
            },
        )
        assert td.txtClientInstructions.text == "Check brakes"
        assert td.drop_down_staff.items == [("Jane", "Jane")]

        # 2. Quote
        qt = loaded["Quote"].Quote(
            42,
            init_data={
                "job_ref_items": ref_items,
                "instructions": "Check brakes",
                "tech_notes": "Pads low",
                "defects": "Worn pads",
                "priced_defects": "Pads 4500",
                "requested_parts": "Front Pads",
            },
        )
        assert qt.txtPricedDefectsList.text == "Pads 4500"
        assert qt.txtRequestedParts.text == "Front Pads"

        # 3. DuplicateEntries
        de = loaded["DuplicateEntries"].DuplicateEntries(
            42,
            init_data=[{"ID": 101, "JobCardRef": "JC-0042", "Defects": "Dup"}],
        )
        assert de.repeating_panel_1.items == [{"ID": 101, "JobCardRef": "JC-0042", "Defects": "Dup"}]

        # 4. ConfirmQuote
        cf = loaded["ConfirmQuote"].ConfirmQuote(
            42,
            init_data={
                "job_ref_items": ref_items,
                "instructions": "Check brakes",
                "tech_notes": "Pads low",
                "defects": "Worn pads",
                "priced_defects": "Pads 4500",
                "requested_parts": "Front Pads",
                "assigned_parts": [{"Name": "Pads", "Number": "BP-1", "Quantity": 2, "Amount": "4,500.00"}],
            },
        )
        assert len(cf.repeating_panel_assigned_parts.items) == 1
        # Verify string amount formatting fix in ConfirmQuote.btn_AddServices_click
        cf.txtServices.text = "Wheel Alignment"
        cf.txtAmount.text = "2500"
        cf.refresh = MagicMock()
        cf.btn_AddServices_click()
        assert cf.repeating_panel_assigned_parts.items[-1] == {"Name": "Wheel Alignment", "Amount": "2,500.00"}

        # 5. InServiceForm
        ins = loaded["InServiceForm"].InServiceForm(
            42,
            init_data={
                "job_ref_items": ref_items,
                "instructions": "Check brakes",
                "tech_notes": "Pads low",
                "assigned_technician": "John Tech",
                "defects": "Worn pads",
                "requested_parts": "Front Pads",
                "feedback_items": [{"Item": "Pads", "Quantity": 2}],
            },
        )
        assert ins.text_box_technician.text == "John Tech"
        assert ins.repeating_panel_1.items == [{"Item": "Pads", "Quantity": 2}]

        # 6. VerifyTask
        vt = loaded["VerifyTask"].VerifyTask(
            42,
            init_data={
                "job_ref_items": ref_items,
                "checklist": {
                    "chk_final": True,
                    "chk_torque": True,
                    "time_start": "2026-11-11T08:00:00",
                    "time_end": "2026-11-11T10:00:00",
                },
            },
        )
        assert vt.chk_final.checked is True
        assert vt.lbl_hrs.text == "Total hrs: 2.00"

        # 7. Invoice
        inv = loaded["Invoice"].Invoice(
            42,
            init_data={
                "job_ref_items": ref_items,
                "instructions": "Check brakes",
                "tech_notes": "Pads low",
                "defects": "Worn pads",
                "requested_parts": "Front Pads",
                "assigned_parts": [{"Name": "Pads", "Number": "BP-1", "Quantity": 2, "Amount": "4,500.00", "CarPartID": 77}],
            },
        )
        assert inv.repeating_panel_assigned_parts.items[0]["CarPartID"] == 77

        # ZERO server calls across ALL 7 preloaded form constructions!
        assert server_call.call_count == 0
        assert server_call_s.call_count == 0

        # Speculative part search + 0-RPC part selection inside Quote
        server_call.return_value = [("Brake Pads - BP-1", 77)]
        server_call_s.return_value = {"part_name": "Brake Pads", "part_no": "BP-1", "selling_details": {"Amount": 4500.0}}
        qt.text_box_searchPartNo.text = "BP-1"
        qt.btn_Search_click()
        while timeouts:
            timeouts.pop(0)()
        server_call.reset_mock()
        server_call_s.reset_mock()
        qt.drop_down_selectPart.selected_value = 77
        qt.drop_down_selectPart_change()
        assert server_call.call_count == 0
        assert server_call_s.call_count == 0
        assert qt.lbl_PartName.text == "Brake Pads"
        assert qt.lbl_PartNumber.text == "BP-1"
        assert qt.txtSellingPrice.text == 4500.0
    finally:
        for mod_name, _ in form_specs:
            sys.modules.pop(f"client_code.{mod_name}", None)


def test_workflow_item_template_hover_prewarms_and_opens_modals_with_zero_click_rpcs(monkeypatch):
    alert_mock = MagicMock(return_value=False)
    server_call = MagicMock()
    server_call_s = MagicMock()
    listeners = {}

    def _get_dom_node(btn):
        def _add(evt_name, fn, _opts=None):
            listeners.setdefault((btn.name, evt_name), []).append(fn)
        return SimpleNamespace(addEventListener=_add)

    anvil = _module("anvil", Notification=MagicMock(), alert=alert_mock, get_open_form=MagicMock())
    anvil.__path__ = []
    anvil_tables = _module("anvil.tables", app_tables=MagicMock())
    anvil_tables.__path__ = []
    anvil_server = _module("anvil.server", call=server_call, call_s=server_call_s, no_loading_indicator=nullcontext())
    anvil_users = _module("anvil.users")
    anvil_js = _module("anvil.js", call=MagicMock(), get_dom_node=_get_dom_node, window=SimpleNamespace(setTimeout=MagicMock()))
    anvil.tables = anvil_tables
    anvil.server = anvil_server
    anvil.users = anvil_users
    anvil.js = anvil_js

    quote_cls = MagicMock(side_effect=lambda jid, init_data=None: SimpleNamespace(_form="Quote", jid=jid, init_data=init_data))
    dup_cls = MagicMock(side_effect=lambda jid, init_data=None: SimpleNamespace(_form="DuplicateEntries", jid=jid, init_data=init_data))

    class FakeItemTemplate1:
        def init_components(self, **kw):
            self.item = kw.get("item", {})
            for suffix in ("", "_1", "_2"):
                setattr(self, f"id{suffix}", SimpleNamespace(text=""))
                for lbl in ("make", "owner", "plate", "chassis", "instruction", "date", "status", "technician"):
                    setattr(self, f"label_{lbl}{suffix}", SimpleNamespace(text="", foreground=""))
            self.left_card_panel = SimpleNamespace(visible=True)
            self.middle_card_panel = SimpleNamespace(visible=True)
            self.right_card_panel = SimpleNamespace(visible=True)
            self.button_details = SimpleNamespace(name="left", text="", visible=False, enabled=True)
            self.button_details_1 = SimpleNamespace(name="middle", text="", visible=False, enabled=True)
            self.button_details_2 = SimpleNamespace(name="right", text="", visible=False, enabled=True)

        def raise_event(self, *_a, **_kw):
            pass

    stubs = {
        "anvil": anvil,
        "anvil.tables": anvil_tables,
        "anvil.tables.query": _module("anvil.tables.query"),
        "anvil.server": anvil_server,
        "anvil.users": anvil_users,
        "anvil.js": anvil_js,
        "client_code.TechnicianDefectsAndRequestedParts": _module("client_code.TechnicianDefectsAndRequestedParts", TechnicianDefectsAndRequestedParts=MagicMock()),
        "client_code.Quote": _module("client_code.Quote", Quote=quote_cls),
        "client_code.DuplicateEntries": _module("client_code.DuplicateEntries", DuplicateEntries=dup_cls),
        "client_code.ConfirmQuote": _module("client_code.ConfirmQuote", ConfirmQuote=MagicMock()),
        "client_code.InServiceForm": _module("client_code.InServiceForm", InServiceForm=MagicMock()),
        "client_code.VerifyTask": _module("client_code.VerifyTask", VerifyTask=MagicMock()),
        "client_code.Invoice": _module("client_code.Invoice", Invoice=MagicMock()),
        "client_code.Workflow._anvil_designer": _module(
            "client_code.Workflow._anvil_designer",
            WorkflowTemplate=object,
        ),
        "client_code.Workflow.ItemTemplate1._anvil_designer": _module(
            "client_code.Workflow.ItemTemplate1._anvil_designer",
            ItemTemplate1Template=FakeItemTemplate1,
        ),
    }

    target = "client_code.Workflow.ItemTemplate1"
    monkeypatch.delitem(sys.modules, "client_code.Workflow", raising=False)
    monkeypatch.delitem(sys.modules, target, raising=False)
    for name, mod in stubs.items():
        monkeypatch.setitem(sys.modules, name, mod)

    item_mod = importlib.import_module(target)
    try:
        bundle_42 = {"duplicate_count": 1, "duplicate_entries": [], "job_ref_items": [("JC-42", {"ID": 42, "JobCardRef": "JC-42"})]}
        bundle_43 = {"duplicate_count": 2, "duplicate_entries": [{"ID": 1}, {"ID": 2}], "job_ref_items": [("JC-43", {"ID": 43, "JobCardRef": "JC-43"})]}
        bundle_cache = {42: bundle_42, 43: bundle_43}
        reset_counts_at_alert = []
        workflow_form = SimpleNamespace(reset_view=MagicMock(), refresh_after_modal=MagicMock())
        alert_mock.side_effect = lambda **_kw: (reset_counts_at_alert.append(workflow_form.reset_view.call_count), False)[1]

        row_item = {
            "left": {"id": 42, "make": "BMW X5", "jobcardref": "JC-42", "plate": "KDA 1", "chassis": "WBA1", "instruction": "Oil", "date": datetime.date(2026, 11, 30), "status": "Create Quote", "technician": "John"},
            "middle": {"id": 43, "make": "BMW X3", "jobcardref": "JC-43", "plate": "KDB 2", "chassis": "WBA2", "instruction": "Brakes", "date": datetime.date(2026, 11, 30), "status": "Create Quote", "technician": "John"},
            "right": None,
            "permissions": {"Create Quote": True},
            "bundle_cache": bundle_cache,
            "workflow_form": workflow_form,
        }
        card_row = item_mod.ItemTemplate1(item=row_item)

        # Hovering left button pre-builds Quote(42); hovering middle button pre-builds DuplicateEntries(43)!
        listeners[("left", "pointerenter")][0]()
        listeners[("middle", "pointerenter")][0]()
        assert quote_cls.call_count == 1
        assert dup_cls.call_count == 1
        quote_cls.reset_mock()
        dup_cls.reset_mock()

        # Clicking BOTH buttons resets Workflow to clean column_panel_2 default BEFORE opening alert, with ZERO RPCs!
        card_row.button_details_click()
        card_row.button_details_1_click()
        assert server_call.call_count == 0
        assert server_call_s.call_count == 0
        assert quote_cls.call_count == 0
        assert dup_cls.call_count == 0
        assert reset_counts_at_alert == [1, 2]
        assert alert_mock.call_count == 2
        assert alert_mock.call_args_list[0].kwargs["content"]._form == "Quote"
        assert alert_mock.call_args_list[1].kwargs["content"]._form == "DuplicateEntries"
        # Buttons re-enabled cleanly after modal close!
        assert card_row.button_details.enabled is True
        assert card_row.button_details_1.enabled is True
    finally:
        sys.modules.pop(target, None)
        sys.modules.pop("client_code.Workflow", None)


def test_workflow_status_change_batches_prefetch_and_resets_cleanly_on_hide(monkeypatch):
    timeouts = []
    server_call = MagicMock()
    server_call_s = MagicMock(
        side_effect=lambda fn_name, *args: {
            "get_all_jobcards_by_status": {"Create Quote": [1, 2]},
            "get_workflow_forms_batch": {
                "42": {"job_id": 42, "duplicate_count": 1},
                "43": {"job_id": 43, "duplicate_count": 2},
            },
        }.get(fn_name, {})
    )

    anvil = _module("anvil", Notification=MagicMock())
    anvil.__path__ = []
    anvil_tables = _module("anvil.tables", app_tables=MagicMock())
    anvil_tables.__path__ = []
    anvil_server = _module("anvil.server", call=server_call, call_s=server_call_s, no_loading_indicator=nullcontext())
    anvil_users = _module("anvil.users")
    anvil_js = _module(
        "anvil.js",
        call=MagicMock(),
        window=SimpleNamespace(setTimeout=lambda fn, _ms=0: timeouts.append(fn), bmaRealtime=None),
    )
    anvil.tables = anvil_tables
    anvil.server = anvil_server
    anvil.users = anvil_users
    anvil.js = anvil_js

    mod_get_data = _module(
        "client_code.ModGetData",
        getTechnicianJobCards=MagicMock(
            return_value=[
                {"id": 42, "plate": "KDB 200B", "status": "Create Quote"},
                {"id": 43, "plate": "KDA 100A", "status": "Create Quote"},
            ]
        ),
    )

    class FakeWorkflowTemplate:
        def init_components(self, **_kw):
            self.cmbStatus = SimpleNamespace(items=[], selected_value=None)
            self.cmbRegNo = SimpleNamespace(items=[], selected_value=None)
            self.txt_RegNo = SimpleNamespace(text="")
            self.vehicle_repeater = SimpleNamespace(items=[], visible=False)
            self.timer_update = SimpleNamespace(interval=0, enabled=False)
            for lbl in (
                "label_CheckedIn",
                "label_CreateQuote",
                "label_ConfirmQuote",
                "label_InService",
                "label_VerifyTask",
                "label_IssueInvoice",
                "label_ReadyForPickup",
            ):
                setattr(self, lbl, SimpleNamespace(text=""))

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
        "client_code.Workflow._anvil_designer": _module(
            "client_code.Workflow._anvil_designer",
            WorkflowTemplate=FakeWorkflowTemplate,
        ),
    }
    monkeypatch.delitem(sys.modules, "client_code.Workflow", raising=False)
    for name, mod in stubs.items():
        monkeypatch.setitem(sys.modules, name, mod)
    import client_code
    monkeypatch.setattr(client_code, "ModGetData", mod_get_data, raising=False)

    wf_mod = importlib.import_module("client_code.Workflow")
    try:
        wf = wf_mod.Workflow({"WORKFLOW": {"main": True, "subs": {"Create Quote": True}}})
        while timeouts:
            timeouts.pop(0)()
        server_call.reset_mock()
        server_call_s.reset_mock()

        # Selecting status derives cmbRegNo in RAM (0 getRegNoUsingStatus RPCs) and prefetches bundles in 1 batch RPC!
        wf.cmbStatus.selected_value = "Create Quote"
        wf.txt_RegNo.text = "draft"
        wf.cmbStatus_change()
        assert server_call.call_count == 0
        assert wf.cmbRegNo.items == ["KDA 100A", "KDB 200B"]

        while timeouts:
            timeouts.pop(0)()
        assert server_call_s.call_count == 1
        assert server_call_s.call_args[0][0] == "get_workflow_forms_batch"
        assert set(wf._bundle_cache.keys()) == {42, 43}

        # refresh_after_modal resets column_panel_1 & vehicle_repeater to default column_panel_2 view without re-querying cards
        mod_get_data.getTechnicianJobCards.reset_mock()
        wf.txt_RegNo.text = "KDA"
        wf.refresh_after_modal(42)
        assert wf.cmbStatus.selected_value is None
        assert wf.cmbRegNo.items == []
        assert wf.txt_RegNo.text == ""
        assert wf.vehicle_repeater.items == []
        assert wf.vehicle_repeater.visible is False
        assert mod_get_data.getTechnicianJobCards.call_count == 0
        assert set(wf._bundle_cache.keys()) == {43}

        # Navigating away (form_hide) also resets UI cleanly while preserving RAM bundle cache
        wf.cmbStatus.selected_value = "Create Quote"
        wf.txt_RegNo.text = "KDA"
        wf.form_hide()
        assert wf.cmbStatus.selected_value is None
        assert wf.cmbRegNo.items == []
        assert wf.txt_RegNo.text == ""
        assert wf.vehicle_repeater.items == []
        assert wf.vehicle_repeater.visible is False
        assert set(wf._bundle_cache.keys()) == {43}
    finally:
        sys.modules.pop("client_code.Workflow", None)
