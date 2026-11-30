import anvil.server
import anvil.users
import anvil.tables as tables
import anvil.tables.query as q
from anvil.tables import app_tables
from anvil import *

home_form = None
_contacts_instance = None
_contacts_perms_snapshot = None
_booking_instance = None
_tracker_desktop_instance = None
_tracker_mobile_instance = None
_revision_instance = None
_revision_perms_snapshot = None
_inventory_instance = None
_inventory_perms_snapshot = None
_settings_instance = None
_settings_perms_snapshot = None
_report_instance = None
_report_perms_snapshot = None
_workflow_instance = None
_workflow_perms_snapshot = None


def clear_cached_forms():
    global _contacts_instance, _contacts_perms_snapshot
    global _booking_instance
    global _tracker_desktop_instance, _tracker_mobile_instance
    global _revision_instance, _revision_perms_snapshot
    global _inventory_instance, _inventory_perms_snapshot
    global _settings_instance, _settings_perms_snapshot
    global _report_instance, _report_perms_snapshot
    global _workflow_instance, _workflow_perms_snapshot
    _contacts_instance = None
    _contacts_perms_snapshot = None
    _booking_instance = None
    _tracker_desktop_instance = None
    _tracker_mobile_instance = None
    _revision_instance = None
    _revision_perms_snapshot = None
    _inventory_instance = None
    _inventory_perms_snapshot = None
    _settings_instance = None
    _settings_perms_snapshot = None
    _report_instance = None
    _report_perms_snapshot = None
    _workflow_instance = None
    _workflow_perms_snapshot = None


def prewarm_Booking():
    global _booking_instance
    if _booking_instance is not None:
        return _booking_instance
    from ..Booking import Booking
    _booking_instance = Booking()
    return _booking_instance


def prewarm_Contacts(permissions):
    global _contacts_instance, _contacts_perms_snapshot
    con_perms = (permissions or {}).get("CONTACT")
    if _contacts_instance is not None and _contacts_perms_snapshot == con_perms:
        return _contacts_instance
    from ..Contacts import Contacts
    _contacts_instance = Contacts(permissions)
    _contacts_perms_snapshot = con_perms
    return _contacts_instance


def prewarm_Revision(permissions):
    global _revision_instance, _revision_perms_snapshot
    rev_perms = (permissions or {}).get("REVISION")
    if _revision_instance is not None and _revision_perms_snapshot == rev_perms:
        return _revision_instance
    from ..Revision import Revision
    _revision_instance = Revision(permissions)
    _revision_perms_snapshot = rev_perms
    return _revision_instance


def prewarm_Inventory(permissions):
    global _inventory_instance, _inventory_perms_snapshot
    inv_perms = (permissions or {}).get("INVENTORY")
    if _inventory_instance is not None and _inventory_perms_snapshot == inv_perms:
        return _inventory_instance
    from ..Inventory import Inventory
    _inventory_instance = Inventory(permissions)
    _inventory_perms_snapshot = inv_perms
    return _inventory_instance


def prewarm_Settings(permissions):
    global _settings_instance, _settings_perms_snapshot
    set_perms = (permissions or {}).get("SETTINGS")
    if _settings_instance is not None and _settings_perms_snapshot == set_perms:
        return _settings_instance
    from ..Settings import Settings
    _settings_instance = Settings(permissions)
    _settings_perms_snapshot = set_perms
    return _settings_instance


def prewarm_Report(permissions):
    global _report_instance, _report_perms_snapshot
    rep_perms = (permissions or {}).get("REPORTS")
    if _report_instance is not None and _report_perms_snapshot == rep_perms:
        return _report_instance
    from ..Report import Report
    _report_instance = Report(permissions)
    _report_perms_snapshot = rep_perms
    return _report_instance

def get_form():
    if home_form is None:
        raise Exception("You must set the home form first.")
    return home_form
    
# ******************************** Load Forms in Main Form ***************************

#Load Client Form
def go_Contact(permissions):
    form = get_form()
    contacts_form = prewarm_Contacts(permissions)
    form.load_component(contacts_form)

#Load Job Card Form
def go_JobCard():
    from ..JobCard import JobCard
    form = get_form()
    form.load_component(JobCard())

#Load Booking Form
def go_Booking():
    form = get_form()
    booking_form = prewarm_Booking()
    form.load_component(booking_form)
    
#Load Workflow Form
def prewarm_Workflow(permissions):
    global _workflow_instance, _workflow_perms_snapshot
    wf_perms = (permissions or {}).get("WORKFLOW")
    if _workflow_instance is not None and _workflow_perms_snapshot == wf_perms:
        return _workflow_instance
    from ..Workflow import Workflow
    _workflow_instance = Workflow(permissions)
    _workflow_perms_snapshot = wf_perms
    return _workflow_instance


def go_Workflow(permissions):
    form = get_form()
    wf_form = prewarm_Workflow(permissions)
    form.load_component(wf_form)

#Load Progress Tracker Form
def prewarm_Tracker(is_mobile=None):
    global _tracker_desktop_instance, _tracker_mobile_instance
    if is_mobile is None:
        import anvil.js
        is_mobile = anvil.js.window.innerWidth <= 768
    if is_mobile:
        if _tracker_mobile_instance is None:
            from ..ProgressTrackerMobileView import ProgressTrackerMobileView
            _tracker_mobile_instance = ProgressTrackerMobileView()
        return _tracker_mobile_instance
    if _tracker_desktop_instance is None:
        from ..ProgressTracker import ProgressTracker
        _tracker_desktop_instance = ProgressTracker()
    return _tracker_desktop_instance


def go_Tracker():
    form = get_form()
    form.load_component(prewarm_Tracker())

#Load Revision Form
def go_Revision(permissions):
    form = get_form()
    rev_form = prewarm_Revision(permissions)
    form.load_component(rev_form)
    
#Load Payment Form
def go_Payment():
    from ..Payment import Payment
    form = get_form()
    form.load_component(Payment())

#Load Inventory Form
def go_Inventory(permissions):
    form = get_form()
    inv_form = prewarm_Inventory(permissions)
    form.load_component(inv_form)
    
  
#Load Report Form
def go_Report(permissions):
    form = get_form()
    rep_form = prewarm_Report(permissions)
    form.load_component(rep_form)

#Load PartsHub Form
def go_PartsHub(permissions):
    from ..PartsHub import PartsHub
    form = get_form()
    form.load_component(PartsHub(permissions))

#Load Settings Form
def go_Settings(permissions):
    form = get_form()
    settings_form = prewarm_Settings(permissions)
    form.load_component(settings_form)

#Load FAQs Form
def go_FAQs():
    from ..FAQ import FAQ
    form = get_form()
    form.load_component(FAQ())
    
