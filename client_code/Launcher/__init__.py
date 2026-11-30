from ._anvil_designer import LauncherTemplate
from anvil import *
import anvil.tables as tables
import anvil.tables.query as q
from anvil.tables import app_tables
import anvil.server
import anvil.users
import anvil.js
import json
from anvil.js.window import navigator

_PERMS_STORAGE_KEY = "bma_user_permissions_cache_v1"


def _extract_user_dict(user):
    """Extract plain {'email', 'role_id'} dict without iterating an Anvil LiveObject Row."""
    if user is None:
        return None
    if isinstance(user, dict):
        return {"email": user.get("email"), "role_id": user.get("role_id")}
    try:
        email = user["email"]
    except Exception:
        email = None
    try:
        role_id = user["role_id"]
    except Exception:
        role_id = None
    return {"email": email, "role_id": role_id}


def _prewarm_while_logging_in():
    """Preload hero assets and pre-import target form modules while the login modal is open."""
    try:
        img_cls = getattr(anvil.js.window, "Image", None)
        if img_cls:
            img = img_cls()
            img.src = "_/theme/BMAAutoAccessories.png"
    except Exception:
        pass
    try:
        from .. import Main as _m  # noqa: F401
        from .. import SelfService as _s  # noqa: F401
    except Exception:
        pass


def _read_cached_permissions(email, role_id):
    """Read cached permissions from browser sessionStorage if email & role_id match."""
    if not email or role_id is None:
        return None
    try:
        raw = anvil.js.window.sessionStorage.getItem(_PERMS_STORAGE_KEY)
        if not raw:
            return None
        cached = json.loads(raw)
        if cached.get("email") == email and cached.get("role_id") == role_id:
            return cached
    except Exception:
        pass
    return None


def _write_cached_permissions(email, role_id, permissions, is_technician):
    """Persist permissions in browser sessionStorage for instant reload hydration."""
    if not email or role_id is None:
        return
    try:
        payload = json.dumps({
            "email": email,
            "role_id": role_id,
            "permissions": permissions or {},
            "is_technician": bool(is_technician),
        })
        anvil.js.window.sessionStorage.setItem(_PERMS_STORAGE_KEY, payload)
    except Exception:
        pass


class Launcher(LauncherTemplate):
    def __init__(self, **properties):
        # Set Form properties and Data Bindings.
        self.init_components(**properties)

        # Any code you write here will run before the form opens.
        anvil.js.call("replaceBanner")
        user = anvil.users.get_user()
        if user is None:
            try:
                anvil.js.window.setTimeout(_prewarm_while_logging_in, 0)
            except Exception:
                pass
            while user is None:
                user = anvil.users.login_with_form() or anvil.users.get_user()

        user_dict = _extract_user_dict(user)
        email = user_dict.get("email") if user_dict else None
        role_id = user_dict.get("role_id") if user_dict else None

        # Fast path: hydrate in <1ms from sessionStorage (0 server RPCs in Launcher!)
        cached = _read_cached_permissions(email, role_id)
        hydrated_from_cache = False
        self_service_bootstrap = None
        initial_notifications = None

        if cached:
            self.permissions = cached.get("permissions", {})
            is_technician = bool(cached.get("is_technician"))
            hydrated_from_cache = True
        else:
            # Cold session: fetch user, permissions, AND target form bootstrap in 1 silent RPC
            context = None
            try:
                with anvil.server.no_loading_indicator:
                    context = anvil.server.call_s("get_user_session_context", role_id, True)
            except Exception:
                context = None

            if isinstance(context, dict):
                self.permissions = context.get("permissions", {})
                ctx_user = context.get("user")
                if ctx_user:
                    user_dict = _extract_user_dict(ctx_user)
                    email = user_dict.get("email") or email
                    role_id = user_dict.get("role_id") if user_dict.get("role_id") is not None else role_id
                self_service_bootstrap = context.get("self_service_bootstrap")
                initial_notifications = context.get("notifications")
            else:
                try:
                    with anvil.server.no_loading_indicator:
                        self.permissions = anvil.server.call_s("get_user_permissions", role_id) if role_id else {}
                except Exception:
                    self.permissions = {}

            is_technician = (
                bool(context and context.get("is_technician"))
                or bool(self.permissions.get("TECHNICIAN PORTAL", {}).get("main"))
            )
            _write_cached_permissions(email, role_id, self.permissions, is_technician)

        try:
            user_agent = navigator.userAgent
            anvil.js.window.setTimeout(
                lambda: anvil.server.call_s("get_stats", user_agent),
                4000,
            )
        except Exception:
            pass

        if is_technician:
            from ..SelfService import SelfService
            open_form(SelfService(bootstrap_data=self_service_bootstrap))
            return

        from ..Main import Main
        open_form(
            Main(
                permissions=self.permissions,
                user=user_dict,
                revalidate_permissions=hydrated_from_cache,
                initial_notifications=initial_notifications,
            )
        )
        
