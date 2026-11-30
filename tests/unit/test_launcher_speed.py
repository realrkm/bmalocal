import importlib
import json
import sys
import types
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

import server_code.BMALocal as bma
from server_code import _common, notifications, technician_portal, users


def _module(name, **attributes):
    module = types.ModuleType(name)
    for key, value in attributes.items():
        setattr(module, key, value)
    return module


class StrictAnvilUserRow:
    """Simulates an Anvil LiveObject Row where __iter__/__contains__ triggers a blocking network RPC."""

    def __init__(self, email, role_id):
        self._data = {"email": email, "role_id": role_id}
        self.iter_rpc_count = 0

    def __getitem__(self, key):
        return self._data[key]

    def __iter__(self):
        self.iter_rpc_count += 1
        raise AssertionError("Iterating Anvil Row triggered blocking __anvil_iter_page__ RPC!")

    def __contains__(self, key):
        self.iter_rpc_count += 1
        raise AssertionError(f"'in' check for {key!r} on Anvil Row triggered __anvil_iter_page__ RPC!")


def test_get_user_session_context_plain_dict_and_bundled_bootstrap():
    user_row = StrictAnvilUserRow("tech@bmaauto.com", 4)
    tech_perms = {"TECHNICIAN PORTAL": {"main": True, "subs": {}}}
    admin_row = StrictAnvilUserRow("admin@bmaauto.com", 1)
    admin_perms = {"TRACKER": {"main": True, "subs": {}}, "CONTACT": {"main": True, "subs": {}}}
    fake_ss_boot = {
        "parts_taxonomy": [{"Name": "Oil Filter", "Category": "Filters & Fluids", "PartNo": "OF-1"}],
        "jobcards_by_status": [{"id": 1, "JobCardRef": "JC-001", "status": "Checked In"}],
        "technicians": ["John Tech"],
    }
    fake_notifs = {
        "notifications": [{"jobcard": "JC-001", "message": "Ready"}],
        "incomplete_defects": [],
        "technician_portal": [],
        "pricing_alert": [],
    }

    # 1. Technician with include_bootstrap=True gets plain dict user + self_service_bootstrap in 1 RPC
    with patch("anvil.users.get_user", return_value=user_row), \
         patch.object(users, "get_user_permissions", return_value=tech_perms), \
         patch.object(users, "get_self_service_bootstrap", return_value=fake_ss_boot) as mock_ss:
        ctx = bma.get_user_session_context(include_bootstrap=True)

    assert isinstance(ctx["user"], dict)
    assert ctx["user"] == {"email": "tech@bmaauto.com", "role_id": 4}
    assert user_row.iter_rpc_count == 0
    assert ctx["is_technician"] is True
    assert ctx["self_service_bootstrap"] == fake_ss_boot
    mock_ss.assert_called_once_with()

    # 2. Staff/Admin with include_bootstrap=True gets plain dict user + notifications in 1 RPC
    with patch("anvil.users.get_user", return_value=admin_row), \
         patch.object(users, "get_user_permissions", return_value=admin_perms), \
         patch.object(users, "fetch_all_dashboard_notifications", return_value=fake_notifs) as mock_notifs:
        ctx_admin = bma.get_user_session_context(include_bootstrap=True)

    assert isinstance(ctx_admin["user"], dict)
    assert ctx_admin["user"] == {"email": "admin@bmaauto.com", "role_id": 1}
    assert admin_row.iter_rpc_count == 0
    assert ctx_admin["is_technician"] is False
    assert ctx_admin["notifications"] == fake_notifs
    mock_notifs.assert_called_once_with({"email": "admin@bmaauto.com", "role_id": 1})

    # 3. Unauthenticated caller returns empty context safely without bootstrap data
    with patch("anvil.users.get_user", return_value=None):
        unauth_ctx = bma.get_user_session_context(include_bootstrap=True)
    assert unauth_ctx["user"] is None
    assert unauth_ctx["permissions"] == {}
    assert unauth_ctx["is_technician"] is False
    assert "self_service_bootstrap" not in unauth_ctx
    assert "notifications" not in unauth_ctx


def test_selfservice_and_dashboard_notification_server_caches_and_invalidation():
    _common.invalidate_lookup_cache()
    cursor = MagicMock()
    cursor.fetchall.side_effect = [
        [("Brake Pad", "Brake System", "BP-1")],  # getCarPartNamesAndCategory
        [("Jane Staff",), ("John Tech",)],        # get_technicians_list
        [],                                        # incomplete_defects (call 1)
        [],                                        # technician_portal (call 1)
        [],                                        # incomplete_defects (call 2)
        [],                                        # technician_portal (call 2)
        [("Oil Filter", "Filters & Fluids", "OF-2")],  # getCarPartNamesAndCategory after invalidation
        [("Alice Tech",)],                         # get_technicians_list after invalidation
        [],                                        # incomplete_defects (call 3)
        [],                                        # technician_portal (call 3)
    ]
    cursor.fetchone.side_effect = [
        None,   # tbl_notifications (call 1)
        (1,),   # pricing_alert (call 1 -> cached!)
        None,   # tbl_notifications (call 2 -> pricing_alert served from cache, no 2nd fetchone!)
        None,   # tbl_notifications (call 3 after inventory invalidation)
        None,   # pricing_alert (call 3 -> recomputed!)
    ]

    with patch.object(technician_portal, "_get_current_user"), \
         patch.object(notifications, "_get_current_user"), \
         patch.object(technician_portal, "db_cursor") as tp_db, \
         patch.object(notifications, "db_cursor") as notif_db:
        tp_db.return_value.__enter__.return_value = cursor
        notif_db.return_value.__enter__.return_value = cursor

        parts_1 = bma.getCarPartNamesAndCategory()
        parts_2 = bma.getCarPartNamesAndCategory()
        assert parts_1 == [{"Name": "Brake Pad", "Category": "Brake System", "PartNo": "BP-1"}]
        assert parts_2 == parts_1
        assert tp_db.call_count == 1  # Cached!

        techs_1 = bma.get_technicians_list()
        techs_2 = bma.get_technicians_list()
        assert techs_1 == ["Jane Staff", "John Tech"]
        assert techs_2 == techs_1
        assert tp_db.call_count == 2  # Cached!

        n1 = bma.fetch_all_dashboard_notifications({"email": "admin@bmaauto.com", "role_id": 1})
        n2 = bma.fetch_all_dashboard_notifications({"email": "admin@bmaauto.com", "role_id": 1})
        assert n1["pricing_alert"] == [{"has_alert": True}]
        assert n2["pricing_alert"] == [{"has_alert": True}]
        # Call 1 executed 4 SQL queries; Call 2 executed only 3 (skipped heavy tbl_stockparts GROUP BY!)
        assert cursor.execute.call_count == 2 + 4 + 3

        # Realtime events on inventory and contacts invalidate respective caches
        with patch.object(_common, "_ensure_realtime_publisher_started"):
            _common.publish_realtime_event("inventory", "stock_updated")
            _common.publish_realtime_event("contacts", "staff_updated")

        parts_3 = bma.getCarPartNamesAndCategory()
        techs_3 = bma.get_technicians_list()
        n3 = bma.fetch_all_dashboard_notifications({"email": "admin@bmaauto.com", "role_id": 1})
        assert parts_3 == [{"Name": "Oil Filter", "Category": "Filters & Fluids", "PartNo": "OF-2"}]
        assert techs_3 == ["Alice Tech"]
        assert n3["pricing_alert"] == []

    # Unauthenticated rejection
    with patch.object(technician_portal, "_get_current_user", side_effect=PermissionError("Authentication required")), \
         patch.object(notifications, "_get_current_user", side_effect=PermissionError("Authentication required")):
        with pytest.raises(PermissionError, match="Authentication required"):
            bma.getCarPartNamesAndCategory()
        with pytest.raises(PermissionError, match="Authentication required"):
            bma.get_technicians_list()
        with pytest.raises(PermissionError, match="Authentication required"):
            bma.fetch_all_dashboard_notifications({"role_id": 1})

    _common.invalidate_lookup_cache()


def test_launcher_routes_to_selfservice_and_main_in_one_silent_rpc_or_zero_rpc_cache(monkeypatch):
    storage = {}
    session_storage = SimpleNamespace(
        getItem=lambda k: storage.get(k),
        setItem=lambda k, v: storage.__setitem__(k, v),
        removeItem=lambda k: storage.pop(k, None),
    )
    timeouts = []
    open_form_mock = MagicMock()
    server_call = MagicMock()
    server_call_s = MagicMock()
    get_user_mock = MagicMock()
    login_mock = MagicMock()

    main_cls_mock = MagicMock(side_effect=lambda **kw: SimpleNamespace(_kind="Main", **kw))
    selfservice_cls_mock = MagicMock(side_effect=lambda **kw: SimpleNamespace(_kind="SelfService", **kw))

    js_window = SimpleNamespace(
        navigator=SimpleNamespace(userAgent="TestBrowser/1.0"),
        sessionStorage=session_storage,
        setTimeout=lambda fn, ms=0: timeouts.append((fn, ms)),
        Image=MagicMock(return_value=SimpleNamespace(src="")),
    )
    anvil_js = _module("anvil.js", call=MagicMock(), window=js_window)
    anvil_server = _module(
        "anvil.server",
        call=server_call,
        call_s=server_call_s,
        no_loading_indicator=nullcontext(),
    )
    anvil_users = _module("anvil.users", get_user=get_user_mock, login_with_form=login_mock)
    anvil_tables = _module("anvil.tables", app_tables=MagicMock())
    anvil_tables.__path__ = []
    anvil = _module("anvil", open_form=open_form_mock)
    anvil.__path__ = []
    anvil.js = anvil_js
    anvil.server = anvil_server
    anvil.users = anvil_users
    anvil.tables = anvil_tables

    class FakeLauncherTemplate:
        def init_components(self, **_kw):
            pass

    stubs = {
        "anvil": anvil,
        "anvil.tables": anvil_tables,
        "anvil.tables.query": _module("anvil.tables.query"),
        "anvil.server": anvil_server,
        "anvil.users": anvil_users,
        "anvil.js": anvil_js,
        "anvil.js.window": js_window,
        "client_code.Main": _module("client_code.Main", Main=main_cls_mock),
        "client_code.SelfService": _module("client_code.SelfService", SelfService=selfservice_cls_mock),
        "client_code.Launcher._anvil_designer": _module(
            "client_code.Launcher._anvil_designer",
            LauncherTemplate=FakeLauncherTemplate,
        ),
    }

    target = "client_code.Launcher"
    monkeypatch.delitem(sys.modules, target, raising=False)
    for name, mod in stubs.items():
        monkeypatch.setitem(sys.modules, name, mod)
    import client_code
    monkeypatch.setattr(client_code, "Main", stubs["client_code.Main"], raising=False)
    monkeypatch.setattr(client_code, "SelfService", stubs["client_code.SelfService"], raising=False)

    launcher_mod = importlib.import_module(target)
    try:
        # 1. Cold Technician Login: 1 get_user call, 0 blocking server.call, 1 silent call_s with bootstrap!
        tech_row = StrictAnvilUserRow("tech@bmaauto.com", 4)
        get_user_mock.return_value = tech_row
        fake_ss_boot = {"parts_taxonomy": [], "jobcards_by_status": [], "technicians": ["Tech A"]}
        server_call_s.return_value = {
            "user": {"email": "tech@bmaauto.com", "role_id": 4},
            "permissions": {"TECHNICIAN PORTAL": {"main": True, "subs": {}}},
            "is_technician": True,
            "self_service_bootstrap": fake_ss_boot,
        }

        launcher_mod.Launcher()

        assert get_user_mock.call_count == 1
        assert tech_row.iter_rpc_count == 0
        assert server_call.call_count == 0  # Zero spinner RPCs!
        server_call_s.assert_called_once_with("get_user_session_context", 4, True)
        selfservice_cls_mock.assert_called_once_with(bootstrap_data=fake_ss_boot)
        assert open_form_mock.call_args.args[0]._kind == "SelfService"

        # 2. Warm Technician Reload (sessionStorage hit): ZERO RPCs in Launcher!
        server_call_s.reset_mock()
        open_form_mock.reset_mock()
        selfservice_cls_mock.reset_mock()
        get_user_mock.reset_mock()

        launcher_mod.Launcher()
        assert get_user_mock.call_count == 1
        assert server_call.call_count == 0
        assert server_call_s.call_count == 0  # 0 RPCs on warm reload!
        selfservice_cls_mock.assert_called_once_with(bootstrap_data=None)

        # 3. Cold Admin/Staff Login: 1 silent call_s delivers permissions + initial_notifications to Main!
        storage.clear()
        server_call_s.reset_mock()
        open_form_mock.reset_mock()
        admin_row = StrictAnvilUserRow("admin@bmaauto.com", 1)
        get_user_mock.return_value = admin_row
        fake_notifs = {"notifications": [], "incomplete_defects": [], "technician_portal": [], "pricing_alert": [{"has_alert": True}]}
        admin_perms = {"TRACKER": {"main": True, "subs": {}}}
        server_call_s.return_value = {
            "user": {"email": "admin@bmaauto.com", "role_id": 1},
            "permissions": admin_perms,
            "is_technician": False,
            "notifications": fake_notifs,
        }

        launcher_mod.Launcher()
        assert admin_row.iter_rpc_count == 0
        assert server_call.call_count == 0
        server_call_s.assert_called_once_with("get_user_session_context", 1, True)
        main_cls_mock.assert_called_once_with(
            permissions=admin_perms,
            user={"email": "admin@bmaauto.com", "role_id": 1},
            revalidate_permissions=False,
            initial_notifications=fake_notifs,
        )

        # 4. Warm Admin/Staff Reload (sessionStorage hit): ZERO RPCs in Launcher!
        server_call_s.reset_mock()
        main_cls_mock.reset_mock()
        launcher_mod.Launcher()
        assert server_call.call_count == 0
        assert server_call_s.call_count == 0
        main_cls_mock.assert_called_once_with(
            permissions=admin_perms,
            user={"email": "admin@bmaauto.com", "role_id": 1},
            revalidate_permissions=True,
            initial_notifications=None,
        )
    finally:
        sys.modules.pop(target, None)


def test_main_paints_immediately_with_plain_user_and_preloaded_notifications(monkeypatch):
    timeouts = []
    server_call = MagicMock()
    server_call_s = MagicMock()
    notif_show = MagicMock()
    notif_factory = MagicMock(return_value=SimpleNamespace(show=notif_show))

    js_window = SimpleNamespace(
        navigator=SimpleNamespace(userAgent="TestBrowser/1.0"),
        sessionStorage=SimpleNamespace(getItem=MagicMock(), setItem=MagicMock(), removeItem=MagicMock()),
        setTimeout=lambda fn, ms=0: timeouts.append((fn, ms)),
        clearTimeout=MagicMock(),
        document=SimpleNamespace(hidden=False, addEventListener=MagicMock(), getElementById=MagicMock(return_value=None)),
        bmaRealtime=None,
        setWtChatOpenStatus=MagicMock(),
        setWtCurrentUser=MagicMock(),
        updateWtBadgeDisplay=MagicMock(),
    )
    anvil_js = _module(
        "anvil.js",
        call=MagicMock(),
        get_dom_node=MagicMock(return_value=SimpleNamespace(addEventListener=MagicMock())),
        window=js_window,
    )
    anvil_server = _module("anvil.server", call=server_call, call_s=server_call_s, no_loading_indicator=nullcontext())
    anvil_users = _module("anvil.users", get_user=MagicMock(), logout=MagicMock())
    anvil_tables = _module("anvil.tables", app_tables=MagicMock())
    anvil_tables.__path__ = []
    anvil = _module(
        "anvil",
        Notification=notif_factory,
        alert=MagicMock(),
        open_form=MagicMock(),
        set_default_error_handling=MagicMock(),
        Button=type("Button", (), {}),
    )
    anvil.__path__ = []
    anvil.js = anvil_js
    anvil.server = anvil_server
    anvil.users = anvil_users
    anvil.tables = anvil_tables

    class FakeMainTemplate:
        def init_components(self, **_kw):
            self.column_panel_content = SimpleNamespace(clear=MagicMock(), add_component=MagicMock())
            self.column_panel_main = SimpleNamespace(get_components=lambda: [self.column_panel_content])
            self.column_panel_navigation = SimpleNamespace(get_components=lambda: [])
            self.live_popup = SimpleNamespace(clear=MagicMock(), visible=False, add_component=MagicMock())
            self.fab_btn = SimpleNamespace(tooltip="", enabled=False)
            self.link_1 = SimpleNamespace(visible=False, text=None, foreground="#FFFFFF")
            for btn_name in (
                "btn_Contact", "btn_JobCard", "btn_Booking", "btn_Workflow",
                "btn_Tracker", "btn_Revision", "btn_Payment", "btn_Inventory",
                "btn_Report", "btn_PartsHub", "btn_Settings", "btn_ResetPassword",
                "btn_FAQs", "btn_Logout",
            ):
                setattr(self, btn_name, SimpleNamespace(visible=False, enabled=False))

    # Deliberately omit NotificationsAndAlerts at import time to prove Main lazy-imports it!
    stubs = {
        "anvil": anvil,
        "anvil.tables": anvil_tables,
        "anvil.tables.query": _module("anvil.tables.query"),
        "anvil.server": anvil_server,
        "anvil.users": anvil_users,
        "anvil.js": anvil_js,
        "anvil.js.window": js_window,
        "client_code.ModNavigation": _module("client_code.ModNavigation", clear_cached_forms=MagicMock()),
        "client_code.ModGetData": _module("client_code.ModGetData", handle_server_errors=MagicMock()),
        "client_code.Main._anvil_designer": _module(
            "client_code.Main._anvil_designer",
            MainTemplate=FakeMainTemplate,
        ),
    }

    target = "client_code.Main"
    monkeypatch.delitem(sys.modules, target, raising=False)
    monkeypatch.delitem(sys.modules, "client_code.NotificationsAndAlerts", raising=False)
    for name, mod in stubs.items():
        monkeypatch.setitem(sys.modules, name, mod)
    import client_code
    monkeypatch.setattr(client_code, "ModNavigation", stubs["client_code.ModNavigation"], raising=False)
    monkeypatch.setattr(client_code, "ModGetData", stubs["client_code.ModGetData"], raising=False)

    main_mod = importlib.import_module(target)
    try:
        strict_row = StrictAnvilUserRow("admin@bmaauto.com", 1)
        init_notifs = {
            "notifications": [],
            "incomplete_defects": [{"jobcard": "JC-1", "message": "Missing"}],
            "technician_portal": [],
            "pricing_alert": [{"has_alert": True}],
        }
        form = main_mod.Main(
            permissions={"TRACKER": {"main": True, "subs": {}}},
            user=strict_row,
            revalidate_permissions=False,
            initial_notifications=init_notifs,
        )

        # Zero Row iteration RPCs, zero server calls during Main.__init__, badge applied immediately!
        assert strict_row.iter_rpc_count == 0
        assert isinstance(form.user, dict)
        assert form.user == {"email": "admin@bmaauto.com", "role_id": 1}
        assert server_call.call_count == 0
        assert server_call_s.call_count == 0
        assert form.btn_Tracker.visible is True
        assert form.btn_Settings.visible is False
        assert form.link_1.visible is True
        assert form.link_1.text == "2"
        # DOM sidebar prewarm listeners deferred past first paint!
        assert anvil_js.get_dom_node.call_count == 0
    finally:
        sys.modules.pop(target, None)


def test_selfservice_consumes_preloaded_bootstrap_and_js_uses_combined_bootstrap(monkeypatch):
    js_window = SimpleNamespace(_bmaSelfServiceBootstrap=None, sessionStorage=SimpleNamespace(removeItem=MagicMock()))
    anvil_js = _module("anvil.js", call=MagicMock(), window=js_window)
    server_call = MagicMock()
    server_call_s = MagicMock(return_value={"parts_taxonomy": [], "jobcards_by_status": [], "technicians": []})
    anvil_server = _module("anvil.server", call=server_call, call_s=server_call_s, no_loading_indicator=nullcontext())
    anvil_users = _module("anvil.users", logout=MagicMock())
    anvil_tables = _module("anvil.tables", app_tables=MagicMock())
    anvil_tables.__path__ = []
    anvil = _module("anvil", BlobMedia=MagicMock(), open_form=MagicMock())
    anvil.__path__ = []
    anvil.js = anvil_js
    anvil.server = anvil_server
    anvil.users = anvil_users
    anvil.tables = anvil_tables

    class FakeSelfServiceTemplate:
        def init_components(self, **_kw):
            pass

    stubs = {
        "anvil": anvil,
        "anvil.tables": anvil_tables,
        "anvil.tables.query": _module("anvil.tables.query"),
        "anvil.server": anvil_server,
        "anvil.users": anvil_users,
        "anvil.js": anvil_js,
        "client_code.SelfService._anvil_designer": _module(
            "client_code.SelfService._anvil_designer",
            SelfServiceTemplate=FakeSelfServiceTemplate,
        ),
    }

    target = "client_code.SelfService"
    monkeypatch.delitem(sys.modules, target, raising=False)
    for name, mod in stubs.items():
        monkeypatch.setitem(sys.modules, name, mod)

    ss_mod = importlib.import_module(target)
    try:
        preloaded = {"parts_taxonomy": [{"Name": "Pad", "Category": "Brake System", "PartNo": "P1"}], "jobcards_by_status": [], "technicians": ["John"]}
        form = ss_mod.SelfService(bootstrap_data=preloaded)
        assert js_window._bmaSelfServiceBootstrap == preloaded

        # First call consumes preloaded bootstrap with ZERO server calls!
        assert form.get_self_service_bootstrap() == preloaded
        assert server_call.call_count == 0
        assert server_call_s.call_count == 0

        # Subsequent refresh uses silent call_s("get_self_service_bootstrap")
        form.get_self_service_bootstrap()
        server_call_s.assert_called_once_with("get_self_service_bootstrap")
    finally:
        sys.modules.pop(target, None)

    # Verify selfservice.js uses get_self_service_bootstrap & _bmaSelfServiceBootstrap instead of 3 blocking awaits
    js_source = (Path(__file__).parents[2] / "theme" / "assets" / "selfservice.js").read_text(encoding="utf-8")
    init_start = js_source.index("async function init()")
    init_block = js_source[init_start:init_start + 2200]
    assert "get_self_service_bootstrap" in init_block
    assert "_bmaSelfServiceBootstrap" in init_block
