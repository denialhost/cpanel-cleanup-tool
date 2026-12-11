"""WHM-only GitHub release checks and verified self-update for CCT."""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

from cct_core import CleanupError, VERSION

GITHUB_REPO = "denialhost/cpanel-cleanup-tool"
# /releases/latest ignores prereleases; CCT historically published those, so list instead.
GITHUB_RELEASES = f"https://api.github.com/repos/{GITHUB_REPO}/releases?per_page=30"
RELEASE_BASE = f"https://github.com/{GITHUB_REPO}/releases/download"
USER_AGENT = f"CCT-WHM/{VERSION} (+https://github.com/{GITHUB_REPO})"
VERSION_RE = re.compile(r"^[0-9]+\.[0-9]+\.[0-9]+$")
LOCK_PATH = Path("/usr/local/cpanel/whostmgr/docroot/cgi/cct/.update.lock")
HTTP_TIMEOUT = 25
INSTALL_TIMEOUT = 240


def parse_version(value):
    text = str(value or "").strip().lstrip("v")
    if not VERSION_RE.fullmatch(text):
        raise CleanupError("Versión no válida.")
    return tuple(int(part) for part in text.split("."))


def version_newer(candidate, current):
    return parse_version(candidate) > parse_version(current)


def _http_get(url, accept="application/json"):
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": accept,
        },
        method="GET",
    )
    try:
        with urllib.request.urlopen(request, timeout=HTTP_TIMEOUT) as response:
            return response.read()
    except urllib.error.HTTPError as exc:
        raise CleanupError(f"GitHub respondió HTTP {exc.code}.") from exc
    except urllib.error.URLError as exc:
        raise CleanupError("No se pudo contactar GitHub para comprobar actualizaciones.") from exc


def _release_from_payload(payload):
    if not isinstance(payload, dict):
        return None
    if payload.get("draft"):
        return None
    tag = str(payload.get("tag_name") or "").strip()
    latest = tag.lstrip("v")
    try:
        parse_version(latest)
    except CleanupError:
        return None
    assets = payload.get("assets") if isinstance(payload.get("assets"), list) else []
    names = {str(item.get("name")) for item in assets if isinstance(item, dict)}
    required = {f"cct-{latest}.tar.gz", "SHA256SUMS", "install-cct.sh", "VERSION"}
    if required - names:
        return None
    return {
        "latest": latest,
        "tag": tag if tag.startswith("v") else f"v{latest}",
        "name": str(payload.get("name") or f"CCT v{latest}"),
        "html_url": str(payload.get("html_url") or f"https://github.com/{GITHUB_REPO}/releases/tag/v{latest}"),
        "published_at": str(payload.get("published_at") or ""),
        "prerelease": bool(payload.get("prerelease")),
    }


def fetch_latest_release():
    """Pick the newest usable GitHub release, including prereleases."""
    payload = json.loads(_http_get(GITHUB_RELEASES).decode("utf-8"))
    if not isinstance(payload, list):
        raise CleanupError("Respuesta de GitHub inválida.")
    chosen = None
    for item in payload:
        release = _release_from_payload(item)
        if release is None:
            continue
        if chosen is None or version_newer(release["latest"], chosen["latest"]):
            chosen = release
    if chosen is None:
        raise CleanupError("No hay una release usable de CCT en GitHub.")
    return chosen


def check_for_update(current=None):
    installed = str(current or VERSION).strip().lstrip("v")
    parse_version(installed)
    latest = fetch_latest_release()
    available = version_newer(latest["latest"], installed)
    return {
        "installed": installed,
        "latest": latest["latest"],
        "update_available": available,
        "prerelease": latest["prerelease"],
        "release_name": latest["name"],
        "release_url": latest["html_url"],
        "published_at": latest["published_at"],
        "checked_at": int(time.time()),
    }


def _sha256_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def _checksum_for(sums_text, filename):
    matches = []
    for line in sums_text.splitlines():
        parts = line.split()
        if len(parts) != 2:
            continue
        digest, name = parts[0], parts[1].lstrip("*")
        if name == filename and re.fullmatch(r"[0-9a-f]{64}", digest):
            matches.append(digest)
    if len(matches) != 1:
        raise CleanupError(f"No hay una suma SHA-256 válida para {filename}.")
    return matches[0]


def _acquire_lock():
    LOCK_PATH.parent.mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(str(LOCK_PATH), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError as exc:
        age = time.time() - LOCK_PATH.stat().st_mtime
        if age < INSTALL_TIMEOUT + 60:
            raise CleanupError("Ya hay una actualización de CCT en curso.") from exc
        LOCK_PATH.unlink(missing_ok=True)
        fd = os.open(str(LOCK_PATH), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(fd, "w", encoding="ascii") as handle:
        handle.write(str(os.getpid()))


def _release_lock():
    try:
        LOCK_PATH.unlink(missing_ok=True)
    except OSError:
        pass


def apply_update(target_version, current=None):
    """Download the verified public installer and run it as root."""
    if not hasattr(os, "geteuid") or os.geteuid() != 0:
        raise CleanupError("Solo WHM root puede actualizar CCT.")
    installed = str(current or VERSION).strip().lstrip("v")
    target = str(target_version or "").strip().lstrip("v")
    parse_version(installed)
    parse_version(target)
    if not version_newer(target, installed):
        raise CleanupError("La versión indicada no es más reciente que la instalada.")

    latest = fetch_latest_release()
    if latest["latest"] != target:
        raise CleanupError("La versión pedida ya no es la última publicada en GitHub.")

    _acquire_lock()
    work = Path(tempfile.mkdtemp(prefix="cct-whm-update-", dir="/tmp"))
    try:
        base = f"{RELEASE_BASE}/v{target}"
        installer = work / "install-cct.sh"
        checksums = work / "SHA256SUMS"
        installer.write_bytes(_http_get(f"{base}/install-cct.sh", accept="*/*"))
        checksums.write_bytes(_http_get(f"{base}/SHA256SUMS", accept="*/*"))
        expected = _checksum_for(checksums.read_text(encoding="ascii"), "install-cct.sh")
        if not hmac.compare_digest(_sha256_file(installer), expected):
            raise CleanupError("La verificación SHA-256 del instalador falló.")
        installer.chmod(0o700)
        env = os.environ.copy()
        env["CCT_VERSION"] = target
        # Preserve an explicit runtime if the current install recorded one.
        python_path = Path("/usr/local/cpanel/base/frontend/jupiter/cct/python-path")
        if python_path.is_file():
            recorded = python_path.read_text(encoding="ascii").strip()
            if re.fullmatch(r"/[a-zA-Z0-9_./+-]+", recorded) and os.access(recorded, os.X_OK):
                env["CCT_PYTHON"] = recorded
        result = subprocess.run(
            ["/bin/bash", str(installer), target],
            cwd=str(work),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=INSTALL_TIMEOUT,
            check=False,
        )
        output = (result.stdout or b"").decode("utf-8", errors="replace").strip()
        if result.returncode != 0:
            detail = output[-800:] if output else "sin detalle"
            raise CleanupError("La actualización falló: " + detail)
        installed_version = Path("/usr/local/cpanel/base/frontend/jupiter/cct/VERSION")
        if not installed_version.is_file() or installed_version.read_text(encoding="ascii").strip() != target:
            raise CleanupError("La actualización terminó pero VERSION no coincide.")
        return {
            "ok": True,
            "installed": target,
            "previous": installed,
            "release_url": latest["html_url"],
            "message": f"CCT se actualizó a v{target}. Recarga el panel WHM.",
            "log_tail": output[-1200:] if output else "",
        }
    finally:
        _release_lock()
        try:
            for child in sorted(work.rglob("*"), reverse=True):
                if child.is_file() or child.is_symlink():
                    child.unlink(missing_ok=True)
                elif child.is_dir():
                    child.rmdir()
            work.rmdir()
        except OSError:
            pass
