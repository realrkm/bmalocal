from ._anvil_designer import SelfServiceTemplate
from anvil import *
import anvil.server
import anvil.users
import anvil.tables as tables
import anvil.tables.query as q
from anvil.tables import app_tables
import anvil.js
import base64


_INSPECTION_IMAGE_CODES = ("image_1", "image_2", "image_3")
_INSPECTION_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}
_MAX_INSPECTION_IMAGE_BYTES = 10 * 1024 * 1024
_BASE64_ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"


class SelfService(SelfServiceTemplate):
    def __init__(self, bootstrap_data=None, **properties):
        # Set Form properties and Data Bindings.
        self.init_components(**properties)

        # Any code you write here will run before the form opens.
        self._bootstrap_data = bootstrap_data
        try:
            setattr(anvil.js.window, "_bmaSelfServiceBootstrap", bootstrap_data)
        except Exception:
            pass
        anvil.js.call("replaceBanner")

    def get_self_service_bootstrap(self):
        preloaded = getattr(self, "_bootstrap_data", None)
        if preloaded is not None:
            self._bootstrap_data = None
            return preloaded
        with anvil.server.no_loading_indicator:
            return anvil.server.call_s("get_self_service_bootstrap")

    def getCarPartNamesAndCategory(self):
        return anvil.server.call('getCarPartNamesAndCategory')

    def get_technician_jobcards_by_status(self):
        return anvil.server.call("get_technician_jobcards_by_status")

    def get_technicians_list(self):
        return anvil.server.call_s('get_technicians_list')
        
    def save_work_done(self, jobcardref, workdone):
        anvil.server.call("save_work_done_by_technician", jobcardref, workdone)
        return None

    def storeTechDetails(
        self,
        jobcard_ref,
        tech_notes,
        defects,
        parts,
        technician,
        signature_data,
        checklist=None,
        inspection_images=None,
    ):
        inspection_media = (
            self._inspection_photo_media(inspection_images)
            if checklist
            else None
        )
        signature = self.get_signature_image(signature_data)
        JobCardID = anvil.server.call_s("getJobCardID", jobcard_ref)
        if parts is None:
            parts = "None"
        anvil.server.call(
            "saveOrUpdateTechnicianPortalDefectsAndRequestedParts",
            JobCardID,
            tech_notes,
            defects,
            parts,
            technician,
            signature,
            checklist,
            inspection_media,
        )
        return None

    @staticmethod
    def _inspection_photo_media(images):
        if not isinstance(images, dict) or set(images) != set(_INSPECTION_IMAGE_CODES):
            raise ValueError("Please upload all three vehicle inspection photos.")

        media = {}
        for image_code, data_url in images.items():
            if not isinstance(data_url, str) or "," not in data_url:
                raise ValueError("Please upload all three vehicle inspection photos.")
            header, encoded = data_url.split(",", 1)
            content_type = header[5:].split(";", 1)[0].lower() if header.startswith("data:") else ""
            if content_type not in _INSPECTION_IMAGE_TYPES or ";base64" not in header:
                raise ValueError("Use JPEG, PNG, or WebP files for inspection photos.")
            padding = len(encoded) - len(encoded.rstrip("="))
            payload = encoded[:-padding] if padding else encoded
            expected_remainder = (0, 3, 2)
            if (
                len(encoded) % 4
                or padding > 2
                or len(payload) % 4 != expected_remainder[padding]
                or any(character not in _BASE64_ALPHABET for character in payload)
            ):
                raise ValueError("An inspection photo could not be read.")
            try:
                image_bytes = base64.b64decode(encoded)
            except (ValueError, TypeError):
                raise ValueError("An inspection photo could not be read.")
            if not image_bytes or len(image_bytes) > _MAX_INSPECTION_IMAGE_BYTES:
                raise ValueError("Inspection photos must be smaller than 10 MB.")
            media[image_code] = BlobMedia(
                content_type, image_bytes, name=image_code
            )
        return media

    def getVehicleInspectionPhotos(self, jobcard_ref):
        inspection_data = anvil.server.call(
            "get_vehicle_inspection_by_ref", jobcard_ref
        )
        if not inspection_data:
            return {
                **{image_code: None for image_code in _INSPECTION_IMAGE_CODES},
                "checklist": {"checkboxes": {}, "textboxes": {}},
            }
        if not isinstance(inspection_data, dict):
            raise ValueError("Saved vehicle inspection data is invalid.")
        images = inspection_data.get("images", {})
        result = {
            image_code: (
                "data:{};base64,{}".format(
                    photo.content_type,
                    base64.b64encode(photo.get_bytes()).decode("ascii"),
                )
                if photo is not None
                else None
            )
            for image_code in _INSPECTION_IMAGE_CODES
            for photo in (images.get(image_code),)
        }
        result["checklist"] = {
            "checkboxes": inspection_data.get("checkboxes", {}),
            "textboxes": inspection_data.get("textboxes", {}),
        }
        return result

    def get_signature_image(self, signature_data):
        
        data_url = signature_data

        # Split data URL to get the base64 content
        header, encoded = data_url.split(",", 1)
        binary_data = base64.b64decode(encoded)

        # Create an Anvil Media object
        media = BlobMedia("image/png", binary_data, name="signature.png")

        # Return or store the media for further use
        return media

    def get_jobcard_and_defect_details(self, jobcardref):
        return anvil.server.call("get_jobcard_and_defect_details", jobcardref)

    def getCustomerFeedback(self, jobcardref):
        return anvil.server.call("get_parts_and_feedback_by_jobcardref", jobcardref)

    def getServiceHistory(self, reg_no):
        return anvil.server.call("get_vehicle_service_history", reg_no)

    def getServiceHistoryInspection(self, jobcard_id):
        inspection = anvil.server.call("get_service_history_inspection", int(jobcard_id))
        if not isinstance(inspection, dict):
            raise ValueError("Saved inspection data is invalid.")
        images = inspection.get("images", {})
        encoded_images = {
            image_code: (
                "data:{};base64,{}".format(
                    photo.content_type,
                    base64.b64encode(photo.get_bytes()).decode("ascii"),
                )
                if photo is not None
                else None
            )
            for image_code in _INSPECTION_IMAGE_CODES
            for photo in (images.get(image_code),)
        }
        return {
            "checklist": inspection.get("checklist", []),
            "images": encoded_images,
        }

    def logoutUser(self):
        try:
            setattr(anvil.js.window, "_bmaSelfServiceBootstrap", None)
            anvil.js.window.sessionStorage.removeItem("bma_user_permissions_cache_v1")
            anvil.js.window.sessionStorage.removeItem("bma_selfservice_bootstrap_v1")
        except Exception:
            pass
        try:
            anvil.js.call("disconnectWtChat")
        except Exception:
            pass
        open_form("LogoutBackground")
        anvil.users.logout()