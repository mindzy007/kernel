"""Tweak implementations. Each task takes a log function."""
import codecs
import ctypes
import glob
import os
import queue
import re
import shutil
import subprocess
import threading
import time
import winreg

HKCU, HKLM = winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE
NOWIN = 0x08000000


def set_reg(root, path, name, value):
    with winreg.CreateKeyEx(root, path, 0, winreg.KEY_SET_VALUE) as k:
        winreg.SetValueEx(k, name, 0, winreg.REG_DWORD, value)


HEADER_MARK = "› "
CURRENT = {"log": None, "label": ""}


def use_log(log, label=""):
    """Tell the command helpers which tweak is running. Its log can carry a .progress(fraction, text) callback
    (fraction 0-1; None keeps the bar and only changes the text; -2 shows a moving, endless bar)."""
    CURRENT["log"], CURRENT["label"] = log, label


def _progress_hooks():
    progress = getattr(CURRENT["log"], "progress", None)
    if not progress:
        return None, None
    label = CURRENT["label"] or "Working"
    began, state = time.monotonic(), {"pct": -1.0}

    def on_percent(pct):
        if abs(pct - state["pct"]) >= 0.5:
            state["pct"] = pct
            progress(pct / 100, f"{label} · {pct:.0f}%")

    def on_wait(silent):
        took = int(time.monotonic() - began)
        if state["pct"] < 0 and took >= 2:
            progress(-2.0, f"{label} · working · {took // 60}:{took % 60:02d}")
    return on_percent, on_wait


def run(cmd):
    """Run a command and return its output. While it runs, the toast shows a progress bar if the tool prints
    percentages, or a moving bar if it takes more than a couple of seconds."""
    on_percent, on_wait = _progress_hooks()
    return _run_tool(cmd, on_percent, on_wait)[1].strip()


def t_bing(log):
    set_reg(HKCU, r"Software\Microsoft\Windows\CurrentVersion\Search", "BingSearchEnabled", 0)
    log("Bing web results disabled in Start search (sign out/in or restart Explorer to apply).")


def _gpedit_packages():
    pkgs = []
    for pat in ("ClientExtensions", "ClientTools"):
        pkgs += glob.glob(os.path.expandvars(
            rf"%SystemRoot%\servicing\Packages\Microsoft-Windows-GroupPolicy-{pat}-Package~3*.mum"))
    return pkgs


def t_group_policy(log):
    if _active_group_policy():
        log("Group Policy Editor is already available.")
        return
    pkgs = _gpedit_packages()
    if not pkgs:
        log("No Group Policy packages found on this system.")
        return
    for p in pkgs:
        log(f"Installing {os.path.basename(p)}")
        log(run(["dism", "/online", "/norestart", f"/add-package:{p}"])[-300:])


def t_dark_mode(log):
    key = r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"
    set_reg(HKCU, key, "AppsUseLightTheme", 0)
    set_reg(HKCU, key, "SystemUsesLightTheme", 0)
    broadcast_setting("ImmersiveColorSet")
    run(["taskkill", "/f", "/im", "explorer.exe"])
    subprocess.Popen(["explorer.exe"], creationflags=NOWIN)
    log("Dark mode forced through the registry; Explorer restarted.")


def _xbox_values(enabled):
    d = 1 if enabled else 0
    set_reg(HKCU, r"Software\Microsoft\GameBar", "UseNexusForGameBarEnabled", d)
    set_reg(HKCU, r"Software\Microsoft\GameBar", "ShowStartupPanel", d)
    set_reg(HKCU, r"System\GameConfigStore", "GameDVR_Enabled", d)
    dvr = r"Software\Microsoft\Windows\CurrentVersion\GameDVR"
    set_reg(HKCU, dvr, "AppCaptureEnabled", d)
    set_reg(HKCU, dvr, "AudioCaptureEnabled", d)
    set_reg(HKCU, dvr, "CursorCaptureEnabled", d)
    if enabled:
        _delete_reg(HKLM, r"SOFTWARE\Policies\Microsoft\Windows\GameDVR", "AllowGameDVR")
    else:
        set_reg(HKLM, r"SOFTWARE\Policies\Microsoft\Windows\GameDVR", "AllowGameDVR", 0)


def t_xbox(log):
    _xbox_values(False)
    log("Xbox Game Bar overlay, controller hints and captures disabled.")


ONEDRIVE_DIRS = (r"%LOCALAPPDATA%\Microsoft\OneDrive", r"%ProgramData%\Microsoft OneDrive",
                 r"%ProgramFiles%\Microsoft OneDrive", r"%ProgramFiles(x86)%\Microsoft OneDrive",
                 r"%SystemDrive%\OneDriveTemp")


def _microsoft_signed(path):
    import apps
    status, signer, _ = apps._signature(path)
    return status == "Valid" and "microsoft" in signer.lower()


def t_onedrive(log):
    run(["taskkill", "/f", "/im", "OneDrive.exe"])
    for sub in ("SysWOW64", "System32"):
        setup = os.path.expandvars(rf"%SystemRoot%\{sub}\OneDriveSetup.exe")
        if os.path.isfile(setup):
            log(f"Uninstalling OneDrive with {sub}\\OneDriveSetup.exe...")
            run([setup, "/uninstall"])
    local = os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\OneDrive")
    setup = os.path.join(local, "OneDriveSetup.exe")
    for path in glob.glob(os.path.join(local, "*", "OneDriveSetup.exe")) + [setup]:
        if os.path.isfile(path):
            if _microsoft_signed(path):
                run([path, "/uninstall"])
            else:
                log(f"Skipped {path}: it is not signed by Microsoft.")
    for d in ONEDRIVE_DIRS:
        shutil.rmtree(os.path.expandvars(d), ignore_errors=True)
    home = os.path.expandvars(r"%USERPROFILE%\OneDrive")
    try:
        os.rmdir(home)
    except OSError:
        if os.path.isdir(home):
            log("Kept your OneDrive folder because it still contains files.")
    _delete_reg(HKCU, r"Software\Microsoft\Windows\CurrentVersion\Run", "OneDrive")
    set_reg(HKLM, r"SOFTWARE\Policies\Microsoft\Windows\OneDrive", "DisableFileSyncNGSC", 1)
    for clsid in ("{018D5C66-4533-4307-9B53-224DE2ED1FE6}", "{04271989-C4D2-4E5C-8E3F-9B7D7BBE1D5B}"):
        for path in (rf"Software\Classes\CLSID\{clsid}", rf"Software\Classes\WOW6432Node\CLSID\{clsid}"):
            try:
                with winreg.OpenKey(HKCU, path, 0, winreg.KEY_SET_VALUE) as k:
                    winreg.SetValueEx(k, "System.IsPinnedToNameSpaceTree", 0, winreg.REG_DWORD, 0)
            except OSError:
                pass
    log("OneDrive removed. This cannot be undone.")


BLOAT_APPS = [
    ("Sticky Notes", "Microsoft.MicrosoftStickyNotes"),
    ("Sound Recorder", "Microsoft.WindowsSoundRecorder"),
    ("Weather", "Microsoft.BingWeather"),
    ("News", "Microsoft.BingNews"),
    ("Microsoft Family", "MicrosoftCorporationII.MicrosoftFamily"),
    ("Clock", "Microsoft.WindowsAlarms"),
    ("Clipchamp", "Clipchamp.Clipchamp"),
    ("Feedback Hub", "Microsoft.WindowsFeedbackHub"),
    ("Get Help", "Microsoft.GetHelp"),
    ("Tips", "Microsoft.Getstarted"),
    ("Solitaire Collection", "Microsoft.MicrosoftSolitaireCollection"),
    ("Movies & TV", "Microsoft.ZuneVideo"),
    ("Maps", "Microsoft.WindowsMaps"),
    ("Power Automate", "Microsoft.PowerAutomateDesktop"),
    ("Cortana", "Microsoft.549981C3F5F10"),
    ("Microsoft Bing", "Microsoft.BingSearch"),
    ("Microsoft Bing", "Microsoft.Bing"),
    ("Microsoft To Do", "Microsoft.Todos"),
    ("Outlook", "Microsoft.OutlookForWindows"),
    ("Microsoft Teams", "MSTeams"),
    ("Microsoft Teams", "MicrosoftTeams"),
    ("Copilot", "Microsoft.Copilot"),
    ("Copilot", "Microsoft.Windows.Ai.Copilot.Provider"),
]
BLOAT_NAMES = ", ".join(dict.fromkeys(n for n, _ in BLOAT_APPS))
APPX_STORE = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Appx\AppxAllUserStore\Applications"


def _installed_appx():
    names = []
    try:
        with winreg.OpenKey(HKLM, APPX_STORE) as k:
            for i in range(winreg.QueryInfoKey(k)[0]):
                names.append(winreg.EnumKey(k, i).lower())
    except OSError:
        pass
    return names


def t_remove_apps(log):
    last = None
    for display, pkg in BLOAT_APPS:
        if display != last:
            log(f"Removing {display}...")
            last = display
        script = (f"Get-AppxPackage -AllUsers -Name '{pkg}' | Remove-AppxPackage -AllUsers "
                  f"-ErrorAction SilentlyContinue; "
                  f"Get-AppxProvisionedPackage -Online | Where-Object DisplayName -eq '{pkg}' | "
                  f"Remove-AppxProvisionedPackage -Online -ErrorAction SilentlyContinue")
        run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script])
    log("Selected apps removed. This cannot be undone.")


START_STATE_DIR = os.path.expandvars(
    r"%LOCALAPPDATA%\Packages\Microsoft.Windows.StartMenuExperienceHost_cw5n1h2txyewy\LocalState")


def t_clear_start(log):
    import sys
    import time
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    template = os.path.join(base, "assets", "start2.bin")
    if sys.getwindowsversion().build < 22621 or not os.path.isdir(START_STATE_DIR):
        raise RuntimeError("Clearing Start pins needs Windows 11 22H2 or newer.")
    if not os.path.isfile(template):
        raise RuntimeError("assets\\start2.bin is missing from the app files.")
    target = os.path.join(START_STATE_DIR, "start2.bin")
    if os.path.isfile(target) and not os.path.isfile(target + ".bak"):
        shutil.copy2(target, target + ".bak")
    run(["taskkill", "/F", "/IM", "StartMenuExperienceHost.exe"])
    time.sleep(1)
    shutil.copyfile(template, target)
    run(["taskkill", "/F", "/IM", "StartMenuExperienceHost.exe"])
    log("All pinned Start shortcuts removed. Open Start to see the empty layout.")


def _tree_size(path):
    total = 0
    for root, _, files in os.walk(path):
        for name in files:
            try:
                total += os.path.getsize(os.path.join(root, name))
            except OSError:
                pass
    return total


def _format_size(size):
    gb = size / (1024 ** 3)
    return "<0.01 GB" if 0 < gb < 0.01 else f"{gb:.2f} GB"


def _clean_dir(path, log):
    count, freed = 0, 0
    if not os.path.isdir(path):
        return 0, 0
    for entry in os.scandir(path):
        try:
            if entry.is_dir(follow_symlinks=False):
                size = _tree_size(entry.path)
                shutil.rmtree(entry.path)
            else:
                size = entry.stat(follow_symlinks=False).st_size
                os.remove(entry.path)
            count += 1
            freed += size
        except Exception:
            pass
    log(f"{path}: removed {count} items ({_format_size(freed)})")
    return count, freed


class _RecycleBinInfo(ctypes.Structure):
    _fields_ = [("cbSize", ctypes.c_uint32), ("size", ctypes.c_int64), ("items", ctypes.c_int64)]


def _recycle_bin_usage():
    info = _RecycleBinInfo()
    info.cbSize = ctypes.sizeof(info)
    try:
        if ctypes.windll.shell32.SHQueryRecycleBinW(None, ctypes.byref(info)) == 0:
            return int(info.items), int(info.size)
    except Exception:
        pass
    return 0, 0


def t_temp(log):
    total_count, total_size = 0, 0
    for path in (os.environ.get("TEMP", ""), os.path.expandvars(r"%SystemRoot%\Temp"), os.path.expandvars(r"%SystemRoot%\Prefetch")):
        count, freed = _clean_dir(path, log)
        total_count += count
        total_size += freed
    bin_count, bin_size = _recycle_bin_usage()
    run(["powershell", "-NoProfile", "-Command", "Clear-RecycleBin -Force -ErrorAction SilentlyContinue"])
    after_count, after_size = _recycle_bin_usage()
    bin_count, bin_size = max(0, bin_count - after_count), max(0, bin_size - after_size)
    log(f"Recycle Bin emptied: {bin_count} items ({_format_size(bin_size)})")
    total_count += bin_count
    total_size += bin_size
    log(f"System Cleanup finished: {_format_size(total_size)} removed across {total_count} items.")


NVIDIA_CACHE_SCRIPT = r"""
foreach ($Proc in @("nvcontainer", "NVIDIA Share")) {
    if (Get-Process -Name $Proc -ErrorAction SilentlyContinue) {
        Write-Output "Stopping process: $Proc"
        Stop-Process -Name $Proc -Force -ErrorAction SilentlyContinue
    } else {
        Write-Output "Process not running: $Proc"
    }
}
$NvidiaCaches = @(
    "$env:LocalAppData\D3DSCache",
    "$env:LocalAppData\NVIDIA\GLCache",
    "$env:AppData\NVIDIA\ComputeCache",
    "$env:LocalAppData\NVIDIA Corporation\NV_Cache" # Left as a fallback for older driver versions
)

foreach ($CachePath in $NvidiaCaches) {
    # Test-Path safely checks if the directory actually exists before doing anything
    if (Test-Path $CachePath) {
        $Items = @(Get-ChildItem -Path $CachePath -Force)
        Write-Output "Clearing cache in: $CachePath ($($Items.Count) items)"
        $Items | Remove-Item -Recurse -Force -ErrorAction SilentlyContinue
        $Left = @(Get-ChildItem -Path $CachePath -Force -ErrorAction SilentlyContinue).Count
        Write-Output "  Done, $Left item(s) left (in use or locked)"
    } else {
        Write-Output "Not found, skipped: $CachePath"
    }
}
"""


def t_nvidia_cache(log):
    log("Clearing NVIDIA shader caches...")
    out = run(["powershell", "-NoProfile", "-NonInteractive", "-Command", NVIDIA_CACHE_SCRIPT])
    for line in out.splitlines():
        if line.strip():
            log(line.rstrip())
    log("NVIDIA cache cleared. Games may stutter for 1-2 minutes on first launch while shaders rebuild.")


def t_ads(log):
    cdm = r"Software\Microsoft\Windows\CurrentVersion\ContentDeliveryManager"
    for n in ("SubscribedContent-338388Enabled", "SubscribedContent-338389Enabled",
              "SubscribedContent-353694Enabled", "SubscribedContent-353696Enabled",
              "SystemPaneSuggestionsEnabled", "SoftLandingEnabled", "SilentInstalledAppsEnabled"):
        set_reg(HKCU, cdm, n, 0)
    set_reg(HKCU, r"Software\Microsoft\Windows\CurrentVersion\AdvertisingInfo", "Enabled", 0)
    log("Suggestions, tips and advertising ID disabled.")


def t_telemetry(log):
    set_reg(HKLM, r"SOFTWARE\Policies\Microsoft\Windows\DataCollection", "AllowTelemetry", 0)
    log("Telemetry set to minimum (Security level; Home/Pro may treat as Required).")


WIDGETS_UI_SCRIPT = r'''
Add-Type -AssemblyName UIAutomationClient,UIAutomationTypes
$A=[Windows.Automation.AutomationElement]
$want=%s
Start-Process "ms-settings:taskbar"
$win=$null; $sw=$null
for($i=0;$i -lt 40 -and -not $sw;$i++){
  Start-Sleep -Milliseconds 400
  $win=$A::RootElement.FindFirst('Children',(New-Object Windows.Automation.PropertyCondition($A::NameProperty,'Settings')))
  if($win){$sw=$win.FindFirst('Descendants',(New-Object Windows.Automation.PropertyCondition($A::AutomationIdProperty,'SystemSettings_DesktopTaskbar_Da_ToggleSwitch')))}
}
if(-not $sw){'NOTFOUND';exit}
$p=$sw.GetCurrentPattern([Windows.Automation.TogglePattern]::Pattern)
$cur=[int]$p.Current.ToggleState
if($cur -ne $want){$p.Toggle(); Start-Sleep -Milliseconds 800}
"STATE=" + [int]$p.Current.ToggleState
try{$win.GetCurrentPattern([Windows.Automation.WindowPattern]::Pattern).Close()}catch{}
'''


def _set_widgets_toggle(on, log):
    out = run(["powershell", "-NoProfile", "-Command", WIDGETS_UI_SCRIPT % (1 if on else 0)])
    if f"STATE={1 if on else 0}" not in out:
        raise RuntimeError("Could not change the Widgets toggle in Settings > Taskbar.")
    log(f"Widgets toggle turned {'on' if on else 'off'}.")


def t_widgets(log):
    _set_widgets_toggle(False, log)
    set_reg(HKCU, r"Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced", "ShowTaskViewButton", 0)
    log("Task View button hidden.")


_CDM = r"Software\Microsoft\Windows\CurrentVersion\ContentDeliveryManager"
_LOCK_BACKUP = r"Software\kernel\LockScreenBackup"
LOCK_SCREEN_VALUES = (  # (hive, key, name, clean value)
    (HKLM, r"SOFTWARE\Policies\Microsoft\Dsh", "DisableWidgetsOnLockScreen", 1),  # weather, news, widgets
    (HKCU, _CDM, "RotatingLockScreenEnabled", 0),  # Windows Spotlight
    (HKCU, _CDM, "RotatingLockScreenOverlayEnabled", 0),  # fun facts, tips, ads
    (HKCU, _CDM, "SubscribedContent-338387Enabled", 0),
    (HKCU, r"Software\Microsoft\Windows\CurrentVersion\PushNotifications", "LockScreenToastEnabled", 0),
    (HKCU, r"Software\Microsoft\Windows\CurrentVersion\Notifications\Settings",
     "NOC_GLOBAL_SETTING_ALLOW_TOASTS_ABOVE_LOCK", 0),
)


LOCK_SCREEN_RESTORE = {
    "RotatingLockScreenOverlayEnabled": 1,
    "SubscribedContent-338387Enabled": 1,
    "LockScreenToastEnabled": 1,
    "NOC_GLOBAL_SETTING_ALLOW_TOASTS_ABOVE_LOCK": 1,
}


def t_lock_screen_widgets(log):
    if _reg(HKCU, _LOCK_BACKUP, "Saved") != 1:  # never overwrite the original settings
        for hive, path, name, _ in LOCK_SCREEN_VALUES:
            old = _reg(hive, path, name)
            if old is None:
                _delete_reg(HKCU, _LOCK_BACKUP, name)
            else:
                set_reg(HKCU, _LOCK_BACKUP, name, old)
        set_reg(HKCU, _LOCK_BACKUP, "Saved", 1)
    for hive, path, name, value in LOCK_SCREEN_VALUES:
        set_reg(hive, path, name, value)
    log("Lock screen cleaned: widgets, Spotlight, tips and notifications off (sign out or restart to apply).")


def _revert_lock_screen(log):
    saved = _reg(HKCU, _LOCK_BACKUP, "Saved") == 1
    for hive, path, name, _ in LOCK_SCREEN_VALUES:
        old = _reg(HKCU, _LOCK_BACKUP, name) if saved else None
        if old is None and name in LOCK_SCREEN_RESTORE:
            set_reg(hive, path, name, LOCK_SCREEN_RESTORE[name])
        elif old is None:  # it wasn't set before, so removing it restores the Windows default
            _delete_reg(hive, path, name)
        else:
            set_reg(hive, path, name, old)
        _delete_reg(HKCU, _LOCK_BACKUP, name)
    _delete_reg(HKCU, _LOCK_BACKUP, "Saved")
    log("Previous lock screen settings restored (sign out or restart to apply).")


def _get_all_ultimate_performance_plans():
    """Extract all Ultimate Performance plan GUIDs from powercfg list."""
    try:
        output = run(["powercfg", "/list"])
    except Exception:
        return []

    plans = []
    lines = output.split('\n')

    for i, line in enumerate(lines):
        if '(Ultimate Performance)' in line:
            match = re.search(r"([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})", line, re.IGNORECASE)
            if match:
                guid = match.group(1)
                if guid not in plans:
                    plans.append(guid)

    return plans


def t_power(log):
    """Activate Ultimate Performance power plan without creating duplicates."""
    existing_plans = _get_all_ultimate_performance_plans()

    if existing_plans:
        for plan_guid in existing_plans:
            result = subprocess.run(["powercfg", "/setactive", plan_guid],
                                  capture_output=True, text=True, creationflags=NOWIN, shell=False)
            if result.returncode == 0:
                log("Ultimate Performance power plan activated.")
                return

    ultimate = "e9a42b02-d5df-448d-aa00-03f14749eb61"
    result = subprocess.run(["powercfg", "/setactive", ultimate],
                          capture_output=True, text=True, creationflags=NOWIN, shell=False)
    if result.returncode == 0:
        log("Ultimate Performance power plan activated.")
        return

    log("Ultimate Performance plan not found, creating...")
    result = subprocess.run(["powercfg", "/duplicatescheme", ultimate],
                          capture_output=True, text=True, creationflags=NOWIN, shell=False)

    if result.returncode != 0:
        raise RuntimeError(f"Could not create Ultimate Performance plan: {(result.stdout + result.stderr).strip()[-300:]}")

    output = (result.stdout + result.stderr).strip()
    match = re.search(r"([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})", output, re.IGNORECASE)
    if not match:
        raise RuntimeError(f"Could not extract GUID from duplicated scheme: {output[-300:]}")

    new_guid = match.group(1)
    result = subprocess.run(["powercfg", "/setactive", new_guid],
                          capture_output=True, text=True, creationflags=NOWIN, shell=False)

    if result.returncode != 0:
        raise RuntimeError(f"Could not activate new Ultimate Performance plan: {(result.stdout + result.stderr).strip()[-300:]}")

    log("Ultimate Performance power plan created and activated.")


def t_time_format(log):
    with winreg.CreateKeyEx(HKCU, r"Control Panel\International", 0, winreg.KEY_SET_VALUE) as k:
        winreg.SetValueEx(k, "sShortDate", 0, winreg.REG_SZ, "MMM d, yyyy")
    ctypes.windll.user32.SendMessageTimeoutW.argtypes = [
        ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_wchar_p,
        ctypes.c_uint, ctypes.c_uint, ctypes.c_void_p]
    ctypes.windll.user32.SendMessageTimeoutW(0xFFFF, 0x001A, 0, "intl", 2, 2000, None)
    log("Taskbar date now shows like 'Oct 27, 2026'.")


def set_str(root, path, name, value):
    with winreg.CreateKeyEx(root, path, 0, winreg.KEY_SET_VALUE) as k:
        winreg.SetValueEx(k, name, 0, winreg.REG_SZ, value)


def broadcast_setting(area):
    ctypes.windll.user32.SendMessageTimeoutW.argtypes = [
        ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_wchar_p,
        ctypes.c_uint, ctypes.c_uint, ctypes.c_void_p]
    ctypes.windll.user32.SendMessageTimeoutW(0xFFFF, 0x001A, 0, area, 2, 2000, None)


def t_end_task(log):
    set_reg(HKCU, r"Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced\TaskbarDeveloperSettings", "TaskbarEndTask", 1)
    run(["taskkill", "/f", "/im", "explorer.exe"])
    subprocess.Popen(["explorer.exe"], creationflags=NOWIN)
    log("'End task' enabled in the taskbar right-click menu (Explorer restarted).")


def t_mouse_accel(log):
    key = r"Control Panel\Mouse"
    for n in ("MouseSpeed", "MouseThreshold1", "MouseThreshold2"):
        set_str(HKCU, key, n, "0")
    params = (ctypes.c_int * 3)(0, 0, 0)
    ctypes.windll.user32.SystemParametersInfoW(0x0004, 0, params, 3)
    log("Enhance pointer precision turned off.")


def t_smart_app_control(log):
    set_reg(HKLM, r"SYSTEM\CurrentControlSet\Control\CI\Policy", "VerifiedAndReputablePolicyState", 0)
    log("Smart App Control turned off (restart required; Windows won't let you turn it back on without a reset).")


def t_sounds(log):
    base = r"AppEvents\Schemes"
    set_str(HKCU, base, "", ".None")
    n = 0
    with winreg.OpenKey(HKCU, base + r"\Apps") as apps:
        for i in range(winreg.QueryInfoKey(apps)[0]):
            app = winreg.EnumKey(apps, i)
            with winreg.OpenKey(apps, app) as a:
                for j in range(winreg.QueryInfoKey(a)[0]):
                    ev = winreg.EnumKey(a, j)
                    try:
                        with winreg.OpenKey(a, ev + r"\.Current", 0, winreg.KEY_SET_VALUE) as c:
                            winreg.SetValueEx(c, "", 0, winreg.REG_SZ, "")
                            n += 1
                    except OSError:
                        pass
    try:
        set_reg(HKLM, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Authentication\LogonUI\BootAnimation",
                "DisableStartupSound", 1)
        set_reg(HKLM, r"SOFTWARE\Microsoft\Windows\CurrentVersion\EditionOverrides",
                "UserSetting_DisableStartupSound", 1)
    except OSError as e:
        log(f"Startup sound: blocked ({e.strerror})")
    log(f"Sound scheme set to 'No Sounds' ({n} events cleared) and startup sound disabled.")


STICKY_OFF = 58
STICKY_MASK = 0x4 | 0x20 | 0x40 | 0x80 | 0x100
STICKY_ICON = 0x20


def _flags(path):
    try:
        return int(_reg(HKCU, path, "Flags"))
    except (TypeError, ValueError):
        return None


def _sticky_all_off():
    """True only when Sticky, Toggle and Filter keys are all disabled the way t_sticky_keys sets them."""
    base = r"Control Panel\Accessibility"
    sticky, toggle, filt = _flags(base + r"\StickyKeys"), _flags(base + r"\ToggleKeys"), _flags(base + r"\Keyboard Response")
    if None in (sticky, toggle, filt):
        return False
    return ((sticky & STICKY_MASK) == STICKY_ICON and not sticky & 0x1
            and not toggle & 0x5 and not filt & 0x5)


def t_sticky_keys(log):
    key = r"Control Panel\Accessibility"
    set_str(HKCU, key + r"\StickyKeys", "Flags", str(STICKY_OFF))
    set_str(HKCU, key + r"\ToggleKeys", "Flags", "58")
    set_str(HKCU, key + r"\Keyboard Response", "Flags", "122")
    sk = (ctypes.c_uint * 2)(8, STICKY_OFF)
    ctypes.windll.user32.SystemParametersInfoW(0x003B, 8, sk, 3)
    log("Sticky/Toggle/Filter Keys shortcut prompts disabled.")


def t_nearby(log):
    cdp = r"Software\Microsoft\Windows\CurrentVersion\CDP"
    set_reg(HKCU, cdp, "CdpSessionUserAuthzPolicy", 0)
    set_reg(HKCU, cdp, "NearShareChannelUserAuthzPolicy", 0)
    set_reg(HKCU, cdp, "NearShareChannelUxMode", 0)
    set_reg(HKCU, cdp, "RomeSdkChannelUserAuthzPolicy", 0)
    set_reg(HKLM, r"SOFTWARE\Policies\Microsoft\Windows\Bluetooth", "AllowDiscoverableMode", 0)
    set_reg(HKLM, r"SOFTWARE\Policies\Microsoft\Windows\System", "EnableCdp", 0)
    broadcast_setting("CDP")
    log("Nearby sharing disabled for this user.")


def t_core_isolation(log):
    set_reg(HKLM, r"SYSTEM\CurrentControlSet\Control\DeviceGuard\Scenarios\HypervisorEnforcedCodeIntegrity",
            "Enabled", 0)
    log("Core isolation > Memory integrity turned off (restart required).")


def t_recall(log):
    log("Recall: applying policy settings...")
    set_reg(HKLM, r"SOFTWARE\Policies\Microsoft\Windows\WindowsAI", "DisableAIDataAnalysis", 1)
    log("Recall: starting Windows feature removal (this may take a few minutes)...")
    out = run(["dism", "/online", "/disable-feature", "/featurename:Recall", "/norestart"])
    log("Recall policy set.")
    log(out[-300:] if out else "DISM returned no output.")


SYSTEM_REPAIR_STEPS = (
    ("DISM CheckHealth", ["DISM", "/Online", "/Cleanup-Image", "/CheckHealth"]),
    ("DISM RestoreHealth", ["DISM", "/Online", "/Cleanup-Image", "/RestoreHealth"]),
    ("SFC /scannow", ["sfc", "/scannow"]),
    ("DISM StartComponentCleanup", ["DISM", "/Online", "/Cleanup-Image", "/StartComponentCleanup"]),
)
ERROR_SUCCESS_REBOOT_REQUIRED = 3010


RUNNING_TOOLS = set()


def stop_running_tools():
    """Stop any repair tool this app started. Called when the app closes: a DISM or SFC left running on its own
    keeps Windows' servicing lock, and the next repair then waits behind it forever."""
    for proc in list(RUNNING_TOOLS):
        try:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True,
                           creationflags=NOWIN, timeout=10)
        except Exception:
            pass


def _stop_leftover_tools(log):
    """Before a repair: end a DISM/SFC that an earlier run left behind (for example the app was closed
    mid-repair). Two servicing operations cannot run at once, so a new one would just hang without progress."""
    for image in ("dism.exe", "dismhost.exe", "sfc.exe"):
        try:
            listing = subprocess.run(["tasklist", "/FI", f"IMAGENAME eq {image}", "/NH"], capture_output=True,
                                     text=True, creationflags=NOWIN, timeout=15).stdout.lower()
            if image in listing:
                log(f"An earlier {image.split('.')[0].upper()} was still running; stopping it so the repair can start.")
                subprocess.run(["taskkill", "/F", "/T", "/IM", image], capture_output=True,
                               creationflags=NOWIN, timeout=15)
        except Exception:
            pass


REPAIR_MARKER = os.path.join(os.environ.get("APPDATA", ""), "kernel", "repair_in_progress")


def _reset_servicing(log):
    """A repair that was cut off (the app closed mid-way) leaves Windows' servicing service half-way through the
    old job, and the next DISM then waits behind it with no output. Stopping that service clears it."""
    log("The last repair was interrupted. Resetting Windows' servicing service first (this takes a moment)...")
    try:
        subprocess.run(["sc", "stop", "TrustedInstaller"], capture_output=True, creationflags=NOWIN, timeout=30)
        for _ in range(25):
            state = subprocess.run(["sc", "query", "TrustedInstaller"], capture_output=True, text=True,
                                   creationflags=NOWIN, timeout=15).stdout
            if "STOPPED" in state:
                return
            time.sleep(1)
        subprocess.run(["taskkill", "/F", "/IM", "TiWorker.exe", "/IM", "TrustedInstaller.exe"],
                       capture_output=True, creationflags=NOWIN, timeout=20)
    except Exception:
        pass


def _run_tool(cmd, on_percent=None, on_wait=None):
    """Run a console tool; returns (exit code, text). SFC writes UTF-16, DISM the OEM code page.

    The output is read while the tool runs: DISM and SFC redraw their progress bar in place (with carriage
    returns, never a newline), so waiting for whole lines or for the process to end showed nothing for minutes.
    on_percent(p) gets each percentage (0-100) as it is printed; on_wait(seconds) is called about once a second
    with how long it has been since the last percentage, so a tool that is silent (waiting on Windows) still
    shows signs of life. stdin is closed so the tool can never sit waiting for input (this app has no console)."""
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                            creationflags=NOWIN, shell=False)
    RUNNING_TOOLS.add(proc)
    chunks = queue.Queue()

    def reader():
        while True:
            data = proc.stdout.read1(4096)
            chunks.put(data)
            if not data:
                return
    threading.Thread(target=reader, daemon=True).start()
    decoder, parts, last = None, [], time.monotonic()
    percent = re.compile(r"(\d{1,3}(?:\.\d+)?)\s*%")
    while True:
        try:
            data = chunks.get(timeout=1.0)
        except queue.Empty:
            if proc.poll() is not None:
                break
            if on_wait:
                on_wait(time.monotonic() - last)
            continue
        if not data:
            break
        if decoder is None:
            decoder = codecs.getincrementaldecoder("utf-16-le" if b"\x00" in data else "oem")("replace")
        chunk = decoder.decode(data)
        parts.append(chunk)
        found = percent.findall(chunk)
        if found:
            last = time.monotonic()
            if on_percent:
                on_percent(min(float(found[-1]), 100.0))
    proc.wait()
    RUNNING_TOOLS.discard(proc)
    text = "".join(parts)
    return proc.returncode, text.replace("\x00", "").replace("\r", "\n")


def _tool_result_lines(text):
    """The meaningful lines of DISM/SFC output, without banners and progress bars."""
    skip = ("deployment image servicing", "version:", "image version:", "beginning system scan",
            "beginning verification")
    lines = []
    for line in text.splitlines():
        s = line.strip()
        if s and "%" not in s and not s.startswith(("[", "=")) and not s.lower().startswith(skip):
            lines.append(s)
    return lines


def t_system_repair(log):
    total = len(SYSTEM_REPAIR_STEPS)
    results = []
    restart_needed = False
    progress = getattr(log, "progress", None)
    interrupted = os.path.exists(REPAIR_MARKER)
    _stop_leftover_tools(log)
    if interrupted:
        _reset_servicing(log)
    os.makedirs(os.path.dirname(REPAIR_MARKER), exist_ok=True)
    open(REPAIR_MARKER, "w").close()
    for number, (label, cmd) in enumerate(SYSTEM_REPAIR_STEPS, 1):
        if restart_needed:
            results.append((label, "SKIPPED (restart first)"))
            continue
        log(f"[{number}/{total}] {label}: running (this can take several minutes)...")
        seen = {"shown": -1.0, "logged": -1}

        def on_wait(silent, number=number, label=label, seen=seen, began=time.monotonic()):
            if progress and silent >= 15:
                shown = seen["shown"]
                where = f"{shown:.0f}% · still working" if shown >= 0 else "preparing (can take a few minutes)"
                took = int(time.monotonic() - began)
                progress(None, f"Step {number}/{total} · {label} · {where} · {took // 60}:{took % 60:02d}")

        def on_percent(pct, number=number, label=label, seen=seen):
            if progress and abs(pct - seen["shown"]) >= 0.5:
                seen["shown"] = pct
                progress((number - 1 + pct / 100) / total, f"Step {number}/{total} · {label} · {pct:.0f}%")
            milestone = int(pct // 10) * 10
            if milestone > seen["logged"] and milestone < 100:
                seen["logged"] = milestone
                log(f"[{number}/{total}] {label}: {milestone}%")
        if progress:
            progress((number - 1) / total, f"Step {number}/{total} · {label}")
        code, text = _run_tool(cmd, on_percent, on_wait)
        low = text.lower()
        if code == ERROR_SUCCESS_REBOOT_REQUIRED or re.search(r"restart|reboot", low):
            state, restart_needed = "RESTART REQUIRED", True
        elif "repairable" in low or "unable to fix" in low:
            state = "WARNING"
        elif code != 0:
            state = "FAILED"
        else:
            state = "OK"
        log(f"[{number}/{total}] {label}: {state}")
        lines = _tool_result_lines(text)
        for line in lines[-3:] or ([f"Exit code {code}."] if state == "FAILED" else []):
            log(f"    {line}")
        results.append((label, state))
    log(f"{HEADER_MARK}Results")
    for label, state in results:
        log(f"  {label}: {state}")
    if restart_needed:
        log("A repair needs a restart to finish. Restart Windows before running any more "
            "maintenance operations; the remaining steps were skipped.")
    log("Restart Windows now to finish applying repairs and cleanup.")
    try:
        os.remove(REPAIR_MARKER)
    except OSError:
        pass


def t_game_mode(log):
    gb = r"Software\Microsoft\GameBar"
    set_reg(HKCU, gb, "AutoGameModeEnabled", 1)
    set_reg(HKCU, gb, "AllowAutoGameMode", 1)
    log("Game Mode turned on.")


HAGS_KEY = r"SYSTEM\CurrentControlSet\Control\GraphicsDrivers"


def t_hags(log):
    set_reg(HKLM, HAGS_KEY, "HwSchMode", 2)
    log("Hardware-accelerated GPU scheduling turned on. Restart Windows for it to take effect.")


def _reg(root, path, name, default=None):
    try:
        with winreg.OpenKey(root, path) as key:
            return winreg.QueryValueEx(key, name)[0]
    except OSError:
        return default


def _all_reg(root, path, names, expected):
    return all(_reg(root, path, name) == expected for name in names)


POWER_KEY = r"SYSTEM\CurrentControlSet\Control\Power\User\PowerSchemes"


def _active_power():
    try:
        guid = _reg(HKLM, POWER_KEY, "ActivePowerScheme")
        if guid:
            if guid.lower() == "e9a42b02-d5df-448d-aa00-03f14749eb61":
                return True
            name = _reg(HKLM, POWER_KEY + "\\" + guid, "FriendlyName")
            if isinstance(name, str):
                return "ultimate performance" in name.lower()
            return False
    except OSError:
        pass
    active_scheme = run(["powercfg", "/getactivescheme"]).lower()
    return "e9a42b02-d5df-448d-aa00-03f14749eb61" in active_scheme or "ultimate performance" in active_scheme


def _active_group_policy():
    return os.path.isfile(os.path.expandvars(r"%SystemRoot%\System32\gpedit.msc"))


def _active_onedrive():
    exes = [os.path.expandvars(p) for p in (
        r"%LOCALAPPDATA%\Microsoft\OneDrive\OneDrive.exe",
        r"%ProgramFiles%\Microsoft OneDrive\OneDrive.exe",
        r"%ProgramFiles(x86)%\Microsoft OneDrive\OneDrive.exe")]
    return not any(os.path.isfile(p) for p in exes)


def _active_remove_apps():
    installed = _installed_appx()
    return not any(n.startswith(pkg.lower() + "_") for _, pkg in BLOAT_APPS for n in installed)


def _active_xbox():
    return (_reg(HKCU, r"Software\Microsoft\GameBar", "UseNexusForGameBarEnabled") == 0
            and _reg(HKCU, r"System\GameConfigStore", "GameDVR_Enabled") == 0
            and _reg(HKCU, r"Software\Microsoft\Windows\CurrentVersion\GameDVR",
                     "AppCaptureEnabled") == 0)


def _active_widgets():
    return (_reg(HKCU, r"Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced",
                 "TaskbarDa") == 0
            and _reg(HKCU, r"Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced",
                     "ShowTaskViewButton") == 0)


ACTIVE_CHECKS = {
    "t_bing": lambda: _reg(HKCU, r"Software\Microsoft\Windows\CurrentVersion\Search",
                           "BingSearchEnabled") == 0,
    "t_ads": lambda: _all_reg(
        HKCU, r"Software\Microsoft\Windows\CurrentVersion\ContentDeliveryManager",
        ("SubscribedContent-338388Enabled", "SubscribedContent-338389Enabled",
         "SubscribedContent-353694Enabled", "SubscribedContent-353696Enabled",
         "SystemPaneSuggestionsEnabled", "SoftLandingEnabled", "SilentInstalledAppsEnabled"), 0)
        and _reg(HKCU, r"Software\Microsoft\Windows\CurrentVersion\AdvertisingInfo", "Enabled") == 0,
    "t_telemetry": lambda: _reg(
        HKLM, r"SOFTWARE\Policies\Microsoft\Windows\DataCollection", "AllowTelemetry") == 0,
    "t_group_policy": _active_group_policy,
    "t_onedrive": _active_onedrive,
    "t_remove_apps": _active_remove_apps,
    "t_xbox": _active_xbox,
    "t_dark_mode": lambda: _all_reg(
        HKCU, r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
        ("AppsUseLightTheme", "SystemUsesLightTheme"), 0),
    "t_power": _active_power,
    "t_widgets": _active_widgets,
    "t_lock_screen_widgets": lambda: all(
        _reg(hive, path, name) == value for hive, path, name, value in LOCK_SCREEN_VALUES),
    "t_time_format": lambda: _reg(HKCU, r"Control Panel\International", "sShortDate") == "MMM d, yyyy",
    "t_end_task": lambda: _reg(
        HKCU, r"Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced\TaskbarDeveloperSettings",
        "TaskbarEndTask") == 1,
    "t_sounds": lambda: _reg(HKCU, r"AppEvents\Schemes", "") == ".None",
    "t_mactype": lambda: _mactype_active(),
    "t_cursor": lambda: _reg(HKCU, r"Control Panel\Cursors", "") == "Big Sur",
    "t_nvidia_profile": lambda: os.path.isfile(NVIDIA_MARKER),
    "t_mouse_accel": lambda: _all_reg(HKCU, r"Control Panel\Mouse",
                                       ("MouseSpeed", "MouseThreshold1", "MouseThreshold2"), "0"),
    "t_sticky_keys": _sticky_all_off,
    "t_hags": lambda: _reg(HKLM, HAGS_KEY, "HwSchMode") == 2,
    "t_game_mode": lambda: _all_reg(HKCU, r"Software\Microsoft\GameBar",
                                     ("AutoGameModeEnabled", "AllowAutoGameMode"), 1),
    "t_smart_app_control": lambda: _reg(
        HKLM, r"SYSTEM\CurrentControlSet\Control\CI\Policy",
        "VerifiedAndReputablePolicyState") == 0,
    "t_core_isolation": lambda: _reg(
        HKLM, r"SYSTEM\CurrentControlSet\Control\DeviceGuard\Scenarios\HypervisorEnforcedCodeIntegrity",
        "Enabled") == 0,
    "t_nearby": lambda: _all_reg(HKCU, r"Software\Microsoft\Windows\CurrentVersion\CDP",
                                 ("CdpSessionUserAuthzPolicy", "NearShareChannelUserAuthzPolicy",
                                  "NearShareChannelUxMode", "RomeSdkChannelUserAuthzPolicy"), 0)
        and _reg(HKLM, r"SOFTWARE\Policies\Microsoft\Windows\Bluetooth",
                 "AllowDiscoverableMode") == 0
        and _reg(HKLM, r"SOFTWARE\Policies\Microsoft\Windows\System", "EnableCdp") == 0,
    "t_recall": lambda: _reg(
        HKLM, r"SOFTWARE\Policies\Microsoft\Windows\WindowsAI", "DisableAIDataAnalysis") == 1,
    "t_hibernate": lambda: _hiberfil_size() == 0,
}


def is_active(fn):
    checker = ACTIVE_CHECKS.get(fn.__name__)
    if checker is None:
        return False
    try:
        return bool(checker())
    except OSError:
        return False


def _delete_reg(root, path, name):
    try:
        with winreg.OpenKey(root, path, 0, winreg.KEY_SET_VALUE) as key:
            winreg.DeleteValue(key, name)
    except FileNotFoundError:
        pass


DEFAULT_CURSORS = {  # Windows Aero; Crosshair and IBeam are empty by default
    "Arrow": "aero_arrow.cur", "Help": "aero_helpsel.cur", "AppStarting": "aero_working.ani",
    "Wait": "aero_busy.ani", "NWPen": "aero_pen.cur", "No": "aero_unavail.cur", "SizeNS": "aero_ns.cur",
    "SizeWE": "aero_ew.cur", "SizeNWSE": "aero_nwse.cur", "SizeNESW": "aero_nesw.cur",
    "SizeAll": "aero_move.cur", "UpArrow": "aero_up.cur", "Hand": "aero_link.cur",
    "Person": "aero_person.cur", "Pin": "aero_pin.cur",
}


def _restore_default_sounds(log):
    """Select the Windows Default scheme, copy each event's default sound back and re-enable the startup sound."""
    base = r"AppEvents\Schemes"
    set_str(HKCU, base, "", ".Default")
    with winreg.OpenKey(HKCU, base + r"\Apps") as apps:
        for i in range(winreg.QueryInfoKey(apps)[0]):
            app = winreg.EnumKey(apps, i)
            with winreg.OpenKey(apps, app) as a:
                for j in range(winreg.QueryInfoKey(a)[0]):
                    event = rf"{base}\Apps\{app}\{winreg.EnumKey(a, j)}"
                    try:
                        with winreg.OpenKey(HKCU, event + r"\.Default") as d:
                            sound, kind = winreg.QueryValueEx(d, "")
                    except OSError:
                        continue
                    with winreg.CreateKeyEx(HKCU, event + r"\.Current", 0, winreg.KEY_SET_VALUE) as c:
                        winreg.SetValueEx(c, "", 0, kind, sound)
    try:
        set_reg(HKLM, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Authentication\LogonUI\BootAnimation",
                "DisableStartupSound", 0)
        set_reg(HKLM, r"SOFTWARE\Microsoft\Windows\CurrentVersion\EditionOverrides",
                "UserSetting_DisableStartupSound", 0)
    except OSError as e:
        log(f"Startup sound: blocked ({e.strerror})")


def revert_tweak(fn, log):
    name = fn.__name__
    if name == "t_bing":
        set_reg(HKCU, r"Software\Microsoft\Windows\CurrentVersion\Search", "BingSearchEnabled", 1)
    elif name == "t_ads":
        path = r"Software\Microsoft\Windows\CurrentVersion\ContentDeliveryManager"
        for value in ("SubscribedContent-338388Enabled", "SubscribedContent-338389Enabled",
                      "SubscribedContent-353694Enabled", "SubscribedContent-353696Enabled",
                      "SystemPaneSuggestionsEnabled", "SoftLandingEnabled",
                      "SilentInstalledAppsEnabled"):
            set_reg(HKCU, path, value, 1)
        set_reg(HKCU, r"Software\Microsoft\Windows\CurrentVersion\AdvertisingInfo", "Enabled", 1)
    elif name == "t_telemetry":
        set_reg(HKLM, r"SOFTWARE\Policies\Microsoft\Windows\DataCollection", "AllowTelemetry", 1)
    elif name == "t_power":
        out = run(["powercfg", "/setactive", "SCHEME_HIGH_PERFORMANCE"])
        if out and "error" in out.lower():
            log(f"Warning switching to High Performance: {out[-100:]}")

        plans = _get_all_ultimate_performance_plans()
        for plan in plans:
            run(["powercfg", "/delete", plan])

        log("Switched to High Performance and deleted all Ultimate Performance plans.")
    elif name == "t_widgets":
        _set_widgets_toggle(True, log)
        set_reg(HKCU, r"Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced", "ShowTaskViewButton", 1)
    elif name == "t_lock_screen_widgets":
        _revert_lock_screen(log)
    elif name == "t_time_format":
        set_str(HKCU, r"Control Panel\International", "sShortDate", "M/d/yyyy")
        broadcast_setting("intl")
    elif name == "t_end_task":
        set_reg(HKCU, r"Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced"
                r"\TaskbarDeveloperSettings", "TaskbarEndTask", 0)
    elif name == "t_sounds":
        _restore_default_sounds(log)
    elif name == "t_mactype":
        base = _mactype_base()
        if not base:
            raise RuntimeError("MacType is not installed. Install it from the Applications tab first.")
        default = os.path.join(base, "ini", "Default.ini")
        if not os.path.isfile(default):
            raise RuntimeError(f"MacType's default profile was not found at {default}.")
        _use_mactype_profile(base, default)
        log("MacType switched back to its default profile.")
    elif name == "t_cursor":
        set_str(HKCU, r"Control Panel\Cursors", "", "Windows Default")
        set_reg(HKCU, r"Control Panel\Cursors", "Scheme Source", 2)
        with winreg.CreateKeyEx(HKCU, r"Control Panel\Cursors", 0, winreg.KEY_SET_VALUE) as k:
            for slot, _ in CURSOR_SLOTS:  # the scheme name alone leaves the custom cursor files in place
                file = DEFAULT_CURSORS.get(slot)
                winreg.SetValueEx(k, slot, 0, winreg.REG_EXPAND_SZ,
                                  rf"%SystemRoot%\cursors\{file}" if file else "")
        ctypes.windll.user32.SystemParametersInfoW(0x0057, 0, None, 3)
    elif name == "t_mouse_accel":
        for value, data in (("MouseSpeed", "1"), ("MouseThreshold1", "6"), ("MouseThreshold2", "10")):
            set_str(HKCU, r"Control Panel\Mouse", value, data)
        params = (ctypes.c_int * 3)(1, 6, 10)
        ctypes.windll.user32.SystemParametersInfoW(0x0004, 0, params, 3)
    elif name == "t_sticky_keys":
        key = r"Control Panel\Accessibility"
        set_str(HKCU, key + r"\StickyKeys", "Flags", "510")
        set_str(HKCU, key + r"\ToggleKeys", "Flags", "58")
        set_str(HKCU, key + r"\Keyboard Response", "Flags", "126")
    elif name == "t_hags":
        set_reg(HKLM, HAGS_KEY, "HwSchMode", 1)
        log("Restart Windows for the change to take effect.")
    elif name == "t_game_mode":
        set_reg(HKCU, r"Software\Microsoft\GameBar", "AutoGameModeEnabled", 0)
        set_reg(HKCU, r"Software\Microsoft\GameBar", "AllowAutoGameMode", 0)
    elif name == "t_smart_app_control":
        _delete_reg(HKLM, r"SYSTEM\CurrentControlSet\Control\CI\Policy",
                    "VerifiedAndReputablePolicyState")
    elif name == "t_core_isolation":
        set_reg(HKLM, r"SYSTEM\CurrentControlSet\Control\DeviceGuard\Scenarios"
                r"\HypervisorEnforcedCodeIntegrity", "Enabled", 1)
    elif name == "t_nearby":
        cdp = r"Software\Microsoft\Windows\CurrentVersion\CDP"
        for value in ("CdpSessionUserAuthzPolicy", "NearShareChannelUserAuthzPolicy",
                      "NearShareChannelUxMode", "RomeSdkChannelUserAuthzPolicy"):
            _delete_reg(HKCU, cdp, value)
        _delete_reg(HKLM, r"SOFTWARE\Policies\Microsoft\Windows\Bluetooth", "AllowDiscoverableMode")
        _delete_reg(HKLM, r"SOFTWARE\Policies\Microsoft\Windows\System", "EnableCdp")
        broadcast_setting("CDP")
    elif name == "t_recall":
        _delete_reg(HKLM, r"SOFTWARE\Policies\Microsoft\Windows\WindowsAI",
                    "DisableAIDataAnalysis")
        out = run(["dism", "/online", "/enable-feature", "/featurename:Recall", "/norestart"])
        if out and "error" in out.lower():
            raise RuntimeError(out[-300:])
    elif name == "t_nvidia_profile":
        _revert_nvidia_profile(log)
    elif name == "t_group_policy":
        for p in glob.glob(os.path.expandvars(
                r"%SystemRoot%\servicing\Packages\Microsoft-Windows-GroupPolicy-Client*-Package~3*.mum")):
            out = run(["dism", "/online", "/norestart", f"/remove-package:{os.path.basename(p)[:-4]}"])
            if out and "error" in out.lower():
                raise RuntimeError(out[-300:])
    elif name == "t_dark_mode":
        key = r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"
        set_reg(HKCU, key, "AppsUseLightTheme", 1)
        set_reg(HKCU, key, "SystemUsesLightTheme", 1)
        broadcast_setting("ImmersiveColorSet")
        run(["taskkill", "/f", "/im", "explorer.exe"])
        subprocess.Popen(["explorer.exe"], creationflags=NOWIN)
    elif name == "t_xbox":
        _xbox_values(True)
    elif name == "t_hibernate":
        log("Running: powercfg /h on")
        out = run(["powercfg", "/h", "on"])
        if out:
            log(out[-300:])
        size = _wait_hiberfil(True)
        if not size:
            raise RuntimeError("powercfg ran, but hiberfil.sys was not created. " + (out[-200:] if out else "Run as administrator."))
        if size > 1:
            log(f"Verified: hibernation is on. hiberfil.sys is using {_format_size(size)}.")
        else:
            log("Verified: hibernation is on.")
    elif name in IRREVERSIBLE or name in ("t_temp", "t_clear_start"):
        raise RuntimeError("This action does not have a safe automatic Windows default to restore.")
    else:
        raise RuntimeError(f"No revert handler is defined for {name}.")
    log(f"{fn.__name__} reverted to its Windows default.")


def _crt_profile(ini_dir):
    """Path (relative to MacType's folder is added by the caller) of the CRT default profile: a profile file
    whose name has both 'crt' and 'default' is preferred, then one that is just CRT, then any with 'crt'."""
    best = None
    for root, _, files in os.walk(ini_dir):
        for fn in files:
            low = fn.lower()
            if not low.endswith(".ini") or "crt" not in low:
                continue
            rank = (0 if "default" in low else 1 if low == "crt.ini" else 2, len(fn))
            if best is None or rank < best[0]:
                best = (rank, os.path.join(root, fn))
    return best[1] if best else None


def _mactype_base():
    return next((d for d in (os.path.expandvars(r"%ProgramFiles%\MacType"),
                             os.path.expandvars(r"%ProgramFiles(x86)%\MacType"))
                 if os.path.isfile(os.path.join(d, "MacTray.exe"))), None)


def _mactype_active():
    """Applied only when MacType starts with Windows AND its current profile is the CRT one. (Checking just the
    startup entry also said 'applied' when an older profile was still selected.)"""
    if not _reg(HKCU, r"Software\Microsoft\Windows\CurrentVersion\Run", "MacType"):
        return False
    base = _mactype_base()
    wanted = _crt_profile(os.path.join(base, "ini")) if base else None
    if not wanted:
        return False
    try:
        with open(os.path.join(base, "MacType.ini"), "rb") as f:
            raw = f.read()
        enc = "utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig"
        sect = ""
        for ln in raw.decode(enc, errors="replace").splitlines():
            line = ln.strip()
            if line.startswith("["):
                sect = line.lower()
            elif sect == "[general]" and line.lower().startswith("alternativefile="):
                current = line.split("=", 1)[1].strip()
                norm = lambda p: os.path.normcase(os.path.normpath(p))
                return norm(current) == norm(os.path.relpath(wanted, base))
    except OSError:
        pass
    return False


def t_mactype(log):
    base = _mactype_base()
    if not base:
        raise RuntimeError("MacType is not installed. Install it from the Applications tab first.")
    ini_dir = os.path.join(base, "ini")
    found = _crt_profile(ini_dir)
    if not found:
        raise RuntimeError(f"No CRT profile was found in {ini_dir}.")
    _use_mactype_profile(base, found)
    set_str(HKCU, r"Software\Microsoft\Windows\CurrentVersion\Run", "MacType", f'"{os.path.join(base, "MacTray.exe")}"')
    log(f"MacType profile set to {os.path.splitext(os.path.basename(found))[0]}; tray app started and added to startup.")


def _use_mactype_profile(base, profile):
    """Select a profile in MacType.ini and restart the tray app so it takes effect."""
    prof = os.path.relpath(profile, base)
    path = os.path.join(base, "MacType.ini")
    with open(path, "rb") as f:
        raw = f.read()
    enc = "utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig"
    lines = raw.decode(enc).splitlines()
    sect, seen = "", set()
    for i, ln in enumerate(lines):
        s = ln.strip()
        if s.startswith("["):
            sect = s.lower()
        for key, val in (("AlternativeFile", prof), ("LoadType", "1"), ("AutoRun", "1")):
            want = "[general]" if key == "AlternativeFile" else "[mactype]"
            if sect == want and s.lower().startswith(key.lower() + "="):
                lines[i] = f"{key}={val}"
                seen.add(key)
    if "AlternativeFile" not in seen:
        lines.insert(lines.index("[General]") + 1 if "[General]" in lines else 0, f"AlternativeFile={prof}")
    with open(path, "wb") as f:
        f.write(("\r\n".join(lines) + "\r\n").encode("utf-16" if enc == "utf-16" else "utf-8"))
    run(["taskkill", "/f", "/im", "MacTray.exe"])
    subprocess.Popen([os.path.join(base, "MacTray.exe")], cwd=base, creationflags=NOWIN)


CURSOR_SLOTS = [
    ("Arrow", "arrow.cur"), ("Help", "helpsel.cur"), ("AppStarting", "working.ani"), ("Wait", "busy.ani"),
    ("Crosshair", "cross.cur"), ("IBeam", "text.cur"), ("NWPen", "pen.cur"), ("No", "unavail.cur"),
    ("SizeNS", "ns.cur"), ("SizeWE", "ew.cur"), ("SizeNWSE", "nwse.cur"), ("SizeNESW", "nesw.cur"),
    ("SizeAll", "move.cur"), ("UpArrow", "arrow_i.cur"), ("Hand", "link.cur"),
    ("Person", "person.cur"), ("Pin", "pin.cur"),
]


def t_cursor(log):
    import sys
    import zipfile
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    z = os.path.join(base, "assets", "bigsur.zip")
    if not os.path.isfile(z):
        raise RuntimeError("Cursor pack is missing from the app files.")
    dest = os.path.expandvars(r"%SystemRoot%\Cursors\Big Sur")
    os.makedirs(dest, exist_ok=True)
    with zipfile.ZipFile(z) as zf:
        zf.extractall(dest)
    log(f"Cursor files copied to {dest}")
    key = r"Control Panel\Cursors"
    paths = [os.path.join(dest, f) for _, f in CURSOR_SLOTS]
    with winreg.CreateKeyEx(HKCU, key, 0, winreg.KEY_SET_VALUE) as k:
        for (name, _), p in zip(CURSOR_SLOTS, paths):
            winreg.SetValueEx(k, name, 0, winreg.REG_EXPAND_SZ, p)
        winreg.SetValueEx(k, "", 0, winreg.REG_SZ, "Big Sur")
        winreg.SetValueEx(k, "Scheme Source", 0, winreg.REG_DWORD, 1)
    with winreg.CreateKeyEx(HKCU, key + r"\Schemes", 0, winreg.KEY_SET_VALUE) as k:
        winreg.SetValueEx(k, "Big Sur", 0, winreg.REG_SZ, ",".join(paths))
    ctypes.windll.user32.SystemParametersInfoW(0x0057, 0, None, 3)
    log("Big Sur cursor scheme installed and applied.")

NVIDIA_MARKER = os.path.join(os.environ.get("APPDATA", ""), "kernel", "nvidia_profile_applied")



class _Fetch:
    def __init__(self, log):
        self.log = log
        self.cancelled = False
        self.fail_msg = ""
        self.path = None
        self.size = 0
        self.done_msg = ""
        self.hash_ok = False

    def update(self, **kw):
        pass


def _npi_exe(log):
    import zipfile
    import apps
    if not glob.glob(os.path.expandvars(r"%SystemRoot%\System32\nvapi64.dll")):
        raise RuntimeError("No NVIDIA driver found. Install the NVIDIA driver first.")
    tool_dir = apps.secure_dir("npi")
    find = lambda: next(iter(glob.glob(os.path.join(tool_dir, "**", "nvidiaProfileInspector.exe"), recursive=True)), None)
    exe = find()
    if not exe:
        log("Downloading NVIDIA Profile Inspector...")
        info = apps.show("Orbmu2k.nvidiaProfileInspector")
        if not info.get("url"):
            raise RuntimeError("Could not look up NVIDIA Profile Inspector (is winget working?).")
        fetch = _Fetch(log)
        if not apps.fetch_file(info["url"], tool_dir, info.get("sha"), "zip", fetch):
            raise RuntimeError(fetch.fail_msg or "Could not download NVIDIA Profile Inspector.")
        with zipfile.ZipFile(fetch.path) as zf:
            zf.extractall(tool_dir)
        os.remove(fetch.path)
        exe = find()
        if not exe:
            raise RuntimeError("nvidiaProfileInspector.exe was not found in the download.")
        if not fetch.hash_ok and not apps._verified(fetch, exe, False):
            shutil.rmtree(tool_dir, ignore_errors=True)
            raise RuntimeError(fetch.fail_msg)
    return exe


def _npi_import(exe, nip):
    r = subprocess.run([exe, "-silent", nip], capture_output=True, text=True,
                       creationflags=NOWIN, timeout=120, cwd=os.path.dirname(exe))
    if r.returncode not in (0, None):
        raise RuntimeError(f"Profile Inspector exited with code {r.returncode}. {(r.stdout + r.stderr).strip()[-200:]}")


def _nvidia_defaults_nip():
    import re
    import sys
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    with open(os.path.join(base, "assets", "profile.nip"), "rb") as f:
        raw = f.read()
    text = raw.decode("utf-16") if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else raw.decode("utf-8-sig")
    text = re.sub(r"<SettingValue>[^<]*</SettingValue>", "<SettingValue>0</SettingValue>", text)
    import apps
    path = os.path.join(apps.secure_dir("tmp"), "kernel_nvidia_defaults.nip")
    with open(path, "w", encoding="utf-16") as f:
        f.write(text)
    return path


def t_nvidia_profile(log):
    import sys
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    exe = _npi_exe(log)
    log("Importing your NVIDIA profile...")
    _npi_import(exe, os.path.join(base, "assets", "profile.nip"))
    log("NVIDIA profile imported.")
    os.makedirs(os.path.dirname(NVIDIA_MARKER), exist_ok=True)
    with open(NVIDIA_MARKER, "w") as f:
        f.write("applied")


def _revert_nvidia_profile(log):
    exe = _npi_exe(log)
    nip = _nvidia_defaults_nip()
    try:
        log("Restoring NVIDIA driver defaults for the profile settings...")
        _npi_import(exe, nip)
    finally:
        if os.path.isfile(nip):
            os.remove(nip)
    if os.path.isfile(NVIDIA_MARKER):
        os.remove(NVIDIA_MARKER)


def _hiberfil_size(root=None):
    root = root or (os.environ.get("SystemDrive", "C:") + "\\")
    try:
        with os.scandir(root) as entries:
            for entry in entries:
                if entry.name.lower() == "hiberfil.sys":
                    try:
                        return entry.stat().st_size
                    except OSError:
                        return 1
    except OSError:
        return None
    return 0


def _wait_hiberfil(present, seconds=10):
    end = time.monotonic() + seconds
    while True:
        size = _hiberfil_size()
        if size is not None and bool(size) == present:
            return size
        if time.monotonic() >= end:
            return size
        time.sleep(0.5)


def t_hibernate(log):
    before = _hiberfil_size()
    if before == 0:
        log("Hibernation is already off: hiberfil.sys is not on the system drive.")
        return
    if before and before > 1:
        log(f"Hibernation is on. hiberfil.sys is using {_format_size(before)}.")
    else:
        log("Hibernation is on.")
    log("Running: powercfg /h off")
    out = run(["powercfg", "/h", "off"])
    if out:
        log(out[-300:])
    after = _wait_hiberfil(False)
    if after is None:
        raise RuntimeError("powercfg ran, but the system drive could not be read to confirm the result.")
    if after:
        raise RuntimeError("powercfg ran, but hiberfil.sys is still there. " + (out[-200:] if out else "Run as administrator."))
    if before and before > 1:
        log(f"Verified: hiberfil.sys is gone. {_format_size(before)} freed.")
    else:
        log("Verified: hiberfil.sys is gone.")
    log("Hibernate and Fast Startup are now unavailable. Sleep still works.")


ONE_SHOT = {"t_temp", "t_system_repair", "t_nvidia_cache"}
ALWAYS_APPLY = {"t_nvidia_profile"}

IRREVERSIBLE = {"t_onedrive", "t_remove_apps", "t_clear_start"}

TASKS = [
    ("Privacy", "Remove Bing from search", "Removes Bing results when searching for items on your PC via start menu and search", t_bing),
    ("Privacy", "Disable ads & suggestions", "Tips, suggested apps and advertising ID", t_ads),
    ("Privacy", "Minimize telemetry", "Reduce diagnostic data collection", t_telemetry),
    ("Storage", "System Cleanup", "Removes temporary system files, clears Windows prefetch data, and empties the Recycle Bin to free up disk space.", t_temp),
    ("System", "Enable Group Policy Editor", "Installs pro version of gpeditor on to your system", t_group_policy),
    ("Performance", "Ultimate performance", "Activate the ultimate performance power plan", t_power),
    ("Appearance", "Hide Widgets", "Removes the Widgets and Task View buttons from the Windows taskbar", t_widgets),
    ("Appearance", "Minimal lock screen", "Removes ads and tips on the lock screen", t_lock_screen_widgets),
    ("Appearance", "Taskbar date format", "Display the date as MMM D, YYYY (e.g. Dec 31, 2050)", t_time_format),
    ("Appearance", "Enable End Task in taskbar", "Adds 'End task' to the right-click menu of taskbar apps", t_end_task),
    ("Appearance", "Disable Windows sounds", "Windows sound scheme set to 'No Sounds' with no startup sound", t_sounds),
    ("Appearance", "MacType settings", "Use the CRT default profile (MacType must be installed)", t_mactype),
    ("Appearance", "Big Sur Cursor", "Install the Big Sur cursor pack and apply it as your cursor scheme", t_cursor),
    ("NVIDIA", "NVIDIA Profile", "Applies a minimal and optimized NVIDIA Profile", t_nvidia_profile),
    ("Input", "Disable enhanced mouse precision", "Turns off pointer acceleration for consistent aim", t_mouse_accel),
    ("Input", "Disable Sticky Keys", "Stops the popup when Shift is pressed five times", t_sticky_keys),
    ("Performance", "Enable Game Mode", "Prioritizes games and limits background activity", t_game_mode),
    ("Performance", "Hardware-accelerated GPU scheduling", "Let the GPU manage its own memory, lowering CPU overhead (restart required)", t_hags),
    ("Security", "Disable Smart App Control", "Disables Smart App Control to prevent it from blocking untrusted, unsigned, or unknown applications, reduces Windows application security.", t_smart_app_control),
    ("Performance", "Disable Core isolation", "Disables Memory Integrity (HVCI) to improve performance and resolve compatibility issues with applications that don't support it (Warning: reduces Windows security protection)", t_core_isolation),
    ("Privacy", "Disable Nearby sharing", "Stops sharing with nearby PCs", t_nearby),
    ("Performance", "Disable Windows Recall (Hidden from users)", "Disables Windows 11 AI-powered feature that acts like a photographic memory for your computer", t_recall),
    ("Apps", "Remove OneDrive", "Fully removes OneDrive, deletes its leftovers and blocks it from coming back", t_onedrive),
    ("Apps", "Remove useless Windows apps", f"Uninstalls: {BLOAT_NAMES}", t_remove_apps),
    ("Appearance", "Clear Start Menu pins", "Removes every pinned shortcut from the Start Menu, requires Windows 11 22H2 or newer", t_clear_start),
    ("Appearance", "Force dark mode", "Turns on dark mode via the registry, even if Windows isn't activated", t_dark_mode),
    ("Performance", "Disable Xbox Game Bar", "Disables Xbox Game Bar Overlay, Xbox accessibility control hints and Xbox capture", t_xbox),
    ("Storage", "Clear NVIDIA cache", "Safely clears temporary NVIDIA cache to fix game stutters. (Games may briefly stutter for 1\u20132 minutes during first launch while the GPU regenerates fresh shader files)", t_nvidia_cache),
    ("Storage", "System file repair & maintenance", "Checks and repairs Windows system files and cleans up old components.", t_system_repair),
    ("System", "Disable hibernation", "Deletes hiberfil.sys to free disk space, often 10-20 GB. Hibernate and Fast Startup stop working while it is off; Sleep is unaffected", t_hibernate),
]
