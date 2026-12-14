import json

import firebase_admin
from firebase_admin import auth, credentials
from flask import current_app


class FirebaseAuthNotConfigured(Exception):
    pass


def _firebase_app():
    try:
        return firebase_admin.get_app("student-auth")
    except ValueError:
        service_account_json = current_app.config.get("FIREBASE_SERVICE_ACCOUNT_JSON")
        if not service_account_json:
            raise FirebaseAuthNotConfigured

        try:
            service_account_info = json.loads(service_account_json)
        except json.JSONDecodeError as error:
            raise FirebaseAuthNotConfigured from error

        if (
            not isinstance(service_account_info, dict)
            or service_account_info.get("project_id") != current_app.config["FIREBASE_PROJECT_ID"]
        ):
            raise FirebaseAuthNotConfigured

        try:
            certificate = credentials.Certificate(service_account_info)
        except (KeyError, ValueError) as error:
            raise FirebaseAuthNotConfigured from error

        return firebase_admin.initialize_app(
            certificate,
            {"projectId": current_app.config["FIREBASE_PROJECT_ID"]},
            name="student-auth",
        )


def verify_firebase_id_token(id_token):
    return auth.verify_id_token(id_token, app=_firebase_app(), check_revoked=True)
