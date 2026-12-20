"""Notificação do Windows (toast) quando um resultado fica pronto e a janela não está em foco.

Usa a API WinRT pelo PowerShell (sem pacote extra). O toast precisa de um AppUserModelID registrado:
se `HKCU\\Software\\Classes\\AppUserModelId\\ThumbnailAI` existir (ver packaging/register_notifications.ps1),
o toast sai com o nome do app; senão usa o ID do Windows PowerShell, que já vem registrado.
"""
from __future__ import annotations

import os
import subprocess
from pathlib import Path
from xml.sax.saxutils import escape

CREATE_NO_WINDOW = 0x08000000 if os.name == "nt" else 0
APP_ID = "ThumbnailAI"
POWERSHELL_ID = "{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\\WindowsPowerShell\\v1.0\\powershell.exe"

SCRIPT = r"""
[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
[Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime] | Out-Null
$xml = New-Object Windows.Data.Xml.Dom.XmlDocument
$xml.LoadXml($env:THUMBAPP_TOAST_XML)
$toast = New-Object Windows.UI.Notifications.ToastNotification $xml
[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($env:THUMBAPP_TOAST_ID).Show($toast)
"""


def _app_id() -> str:
    if os.name != "nt":
        return APP_ID
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, rf"Software\Classes\AppUserModelId\{APP_ID}"):
            return APP_ID
    except OSError:
        return POWERSHELL_ID


def toast(title: str, body: str, image: str | None = None) -> None:
    if os.name != "nt":
        return
    hero = ""
    if image and Path(image).exists():
        hero = f'<image placement="hero" src="{escape(Path(image).resolve().as_uri())}"/>'
    xml = (f'<toast><visual><binding template="ToastGeneric"><text>{escape(title)}</text><text>{escape(body)}</text>{hero}'
           f'</binding></visual><audio src="ms-winsoundevent:Notification.Default"/></toast>')
    env = dict(os.environ, THUMBAPP_TOAST_XML=xml, THUMBAPP_TOAST_ID=_app_id())
    try:
        subprocess.Popen(["powershell", "-NoProfile", "-NonInteractive", "-Command", SCRIPT], env=env,
                         creationflags=CREATE_NO_WINDOW, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        pass
