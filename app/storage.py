import os
from urllib.parse import quote

import requests
from flask import current_app, redirect, send_from_directory


class StorageError(RuntimeError):
    pass


def _supabase_settings():
    config = current_app.config
    return (
        config["SUPABASE_URL"].rstrip("/"),
        config["SUPABASE_SERVICE_ROLE_KEY"],
        config["SUPABASE_STORAGE_BUCKET"],
    )


def _request(method, endpoint, **kwargs):
    base_url, service_key, _ = _supabase_settings()
    headers = kwargs.pop("headers", {})
    headers.update(
        {
            "apikey": service_key,
            "Authorization": f"Bearer {service_key}",
        }
    )
    try:
        response = requests.request(
            method,
            f"{base_url}/storage/v1/{endpoint}",
            headers=headers,
            timeout=(10, 300),
            **kwargs,
        )
    except requests.RequestException as error:
        raise StorageError(f"Supabase Storage request failed: {error}") from error

    if not response.ok:
        detail = response.text[:500]
        raise StorageError(
            f"Supabase Storage returned HTTP {response.status_code}: {detail}"
        )
    return response


def save_upload(file, category, filename):
    if current_app.config["STORAGE_BACKEND"] == "local":
        path = os.path.join(current_app.config["UPLOAD_FOLDER"], category, filename)
        file.save(path)
        return

    _, _, bucket = _supabase_settings()
    object_key = f"{category}/{filename}"
    file.stream.seek(0, os.SEEK_END)
    content_length = file.stream.tell()
    file.stream.seek(0)
    _request(
        "POST",
        f"object/{quote(bucket, safe='')}/{quote(object_key, safe='/')}",
        data=file.stream,
        headers={
            "Content-Type": file.mimetype or "application/octet-stream",
            "Content-Length": str(content_length),
            "x-upsert": "false",
        },
    )


def delete_upload(category, filename):
    if current_app.config["STORAGE_BACKEND"] == "local":
        path = os.path.join(current_app.config["UPLOAD_FOLDER"], category, filename)
        if os.path.exists(path):
            os.remove(path)
        return

    _, _, bucket = _supabase_settings()
    _request(
        "DELETE",
        f"object/{quote(bucket, safe='')}",
        json={"prefixes": [f"{category}/{filename}"]},
    )


def serve_upload(category, filename, as_attachment=False):
    if current_app.config["STORAGE_BACKEND"] == "local":
        return send_from_directory(
            os.path.join(current_app.config["UPLOAD_FOLDER"], category),
            filename,
            as_attachment=as_attachment,
        )

    _, _, bucket = _supabase_settings()
    response = _request(
        "POST",
        f"object/sign/{quote(bucket, safe='')}/{quote(f'{category}/{filename}', safe='/')}",
        json={
            "expiresIn": 3600,
            **({"download": True} if as_attachment else {}),
        },
    )
    try:
        signed_url = response.json()["signedURL"]
    except (ValueError, KeyError, TypeError) as error:
        raise StorageError("Supabase Storage returned an invalid signed URL.") from error

    base_url, _, _ = _supabase_settings()
    if signed_url.startswith("/object/"):
        signed_url = f"{base_url}/storage/v1{signed_url}"
    elif signed_url.startswith("/storage/v1/"):
        signed_url = f"{base_url}{signed_url}"
    return redirect(signed_url)
