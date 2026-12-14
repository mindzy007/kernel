"""App catalog, winget helpers and a direct downloader.

Installers come straight from each publisher: the URL and SHA256 are read from the winget
manifest, the file is fetched from the publisher's own server and the hash is verified.
"""
import hashlib
import json
import glob
import os
import re
import shutil
import ssl
import struct
import subprocess
import tempfile
import threading
import time
import urllib.request
from urllib.parse import quote, unquote, urlparse

NOWIN = 0x08000000


def _ssl_context():
    """Windows' certificate store plus certifi's bundle: a fresh PC or VM often lacks the root
    certificates GitHub and CDNs use until Windows fetches them, which breaks HTTPS downloads."""
    ctx = ssl.create_default_context()
    try:
        import certifi
        ctx.load_verify_locations(certifi.where())
    except Exception:
        pass
    return ctx


_SSL = _ssl_context()


def _open(req, timeout=30):
    return urllib.request.urlopen(req, timeout=timeout, context=_SSL)


def safe_name(raw, fallback="installer"):
    name = os.path.basename(str(raw or "").replace("\\", "/")).strip().strip(".")
    name = re.sub(r'[<>:"|?*\x00-\x1f]', "_", name)
    if name.split(".")[0].upper() in ("CON", "PRN", "AUX", "NUL", "COM1", "COM2", "COM3", "COM4", "LPT1", "LPT2", "LPT3"):
        name = "_" + name
    return name or fallback


def purge_old(path, days=1):
    cutoff = time.time() - days * 86400
    for root, _, files in os.walk(path):
        for f in files:
            full = os.path.join(root, f)
            try:
                if os.path.getmtime(full) < cutoff:
                    os.remove(full)
            except OSError:
                pass


def secure_dir(name):
    root = os.environ.get("ProgramFiles") or r"C:\Program Files"
    path = os.path.join(root, "Kernel", name)
    try:
        os.makedirs(path, exist_ok=True)
        return path
    except OSError:
        fallback = os.path.join(tempfile.gettempdir(), "kernel-" + name)
        os.makedirs(fallback, exist_ok=True)
        return fallback

DIRECT = {"UniversalAudio.UAConnect": "https://www.uaudio.com/apps/uaconnect/win/installer"}

CATALOG = [
    ("Browsers", "Google Chrome", "Google.Chrome", "chrome.google.com"),
    ("Browsers", "Mozilla Firefox", "Mozilla.Firefox", "firefox.com"),
    ("Browsers", "Brave", "Brave.Brave", "brave.com"),
    ("Browsers", "Zen Browser", "Zen-Team.Zen-Browser", "zen-browser.app"),
    ("Browsers", "Vivaldi", "Vivaldi.Vivaldi", "vivaldi.com"),
    ("Communication", "Discord", "Discord.Discord", "discord.com"),
    ("Communication", "Zoom", "Zoom.Zoom", "zoom.us"),
    ("Communication", "Telegram", "Telegram.TelegramDesktop", "telegram.org"),
    ("Communication", "Slack", "SlackTechnologies.Slack", "slack.com"),
    ("Communication", "Vencord", "Vendicated.Vencord", "vencord.dev"),
    ("Gaming", "Steam", "Valve.Steam", "store.steampowered.com"),
    ("Gaming", "Epic Games Launcher", "EpicGames.EpicGamesLauncher", "epicgames.com"),
    ("Gaming", "GOG Galaxy", "GOG.Galaxy", "gog.com"),
    ("Gaming", "Ubisoft Connect", "Ubisoft.Connect", "ubisoft.com"),
    ("Gaming", "EA app", "ElectronicArts.EADesktop", "ea.com"),
    ("Gaming", "Battle.net", "Blizzard.BattleNet", "battle.net"),
    ("Hardware & firmware", "NVIDIA App", "Nvidia.NvidiaApp", "nvidia.com"),
    ("Hardware & firmware", "NVIDIA Profile Inspector", "Orbmu2k.nvidiaProfileInspector", "nvidia.com"),
    ("Hardware & firmware", "Display Driver Uninstaller", "Wagnardsoft.DisplayDriverUninstaller", "wagnardsoft.com"),
    ("Hardware & firmware", "Razer Synapse 4", "RazerInc.RazerInstaller.Synapse4", "razer.com"),
    ("Hardware & firmware", "NZXT CAM", "NZXT.CAM", "nzxt.com"),
    ("Hardware & firmware", "L-Connect 3", "LianLi.LConnect3", "lian-li.com"),
    ("Hardware & firmware", "Elgato Stream Deck", "Elgato.StreamDeck", "elgato.com"),
    ("Hardware & firmware", "UA Connect", "UniversalAudio.UAConnect", "uaudio.com"),
    ("Hardware & firmware", "Logitech G HUB", "Logitech.GHUB", "logitechg.com"),
    ("Hardware & firmware", "Corsair iCUE 5", "Corsair.iCUE.5", "corsair.com"),
    ("Hardware & firmware", "SteelSeries GG", "SteelSeries.GG", "steelseries.com"),
    ("Hardware & firmware", "Focusrite Control 2", "FocusriteAudioEngineeringLtd.FocusriteControl2", "focusrite.com"),
    ("Hardware & firmware", "BatteryHub", "krisgfx9.WirelessBattery", "github.com"),
    ("Hardware & firmware", "DirectX", "Microsoft.DirectX", "microsoft.com"),
    ("Hardware & firmware", "MSI Afterburner", "Guru3D.Afterburner", "msi.com"),
    ("Hardware & firmware", "MSI Center", "MSI.MSICenter", "msi.com"),
    ("Hardware & firmware", "MSI Kombustor", "MSI.Kombustor.4", "msi.com"),
    ("Utilities", "OBS Studio", "OBSProject.OBSStudio", "obsproject.com"),
    ("Utilities", "VLC", "VideoLAN.VLC", "videolan.org"),
    ("Utilities", "Audacity", "Audacity.Audacity", "audacityteam.org"),
    ("Utilities", "HandBrake", "HandBrake.HandBrake", "handbrake.fr"),
    ("Utilities", "NanaZip", "M2Team.NanaZip", "github.com"),
    ("Utilities", "Notepad++", "Notepad++.Notepad++", "notepad-plus-plus.org"),
    ("Utilities", "Everything", "voidtools.Everything", "voidtools.com"),
    ("Utilities", "PowerToys", "Microsoft.PowerToys", "microsoft.com"),
    ("Utilities", "ShareX", "ShareX.ShareX", "getsharex.com"),
    ("Utilities", "qBittorrent", "qBittorrent.qBittorrent", "qbittorrent.org"),
    ("Utilities", "WinDirStat", "WinDirStat.WinDirStat", "windirstat.net"),
    ("Utilities", "Rufus", "Rufus.Rufus", "rufus.ie"),
    ("Utilities", "balenaEtcher", "Balena.Etcher", "etcher.balena.io"),
    ("Utilities", "AnyDesk", "AnyDesk.AnyDesk", "anydesk.com"),
    ("Utilities", "CPU-Z", "CPUID.CPU-Z", "cpuid.com"),
    ("Utilities", "HWMonitor", "CPUID.HWMonitor", "cpuid.com"),
    ("Utilities", "GPU-Z", "TechPowerUp.GPU-Z", "techpowerup.com"),
    ("Utilities", "Blur AutoClicker", "Blur009.BlurAutoClicker", "github.com"),
    ("Utilities", "IObit Unlocker", "IObit.IObitUnlocker", "iobit.com"),
    ("Utilities", "MacType", "MacType.MacType", "github.com"),
    ("Utilities", "Better ClearType Tuner", "bp2008.BetterClearTypeTuner", "github.com"),
    ("Utilities", "ParkControl", "BitSum.ParkControl", "bitsum.com"),
    ("Utilities", "Cloudflare WARP", "Cloudflare.Warp", "cloudflare.com"),
    ("Utilities", "Malwarebytes", "Malwarebytes.Malwarebytes", "malwarebytes.com"),
    ("Developer", "Git", "Git.Git", "git-scm.com"),
    ("Developer", "Visual Studio Code", "Microsoft.VisualStudioCode", "code.visualstudio.com"),
    ("Developer", "Windows Terminal", "Microsoft.WindowsTerminal", "microsoft.com"),
    ("Developer", "Python 3", "Python.Python.3.13", "python.org"),
    ("Developer", "Node.js LTS", "OpenJS.NodeJS.LTS", "nodejs.org"),
    ("Developer", "GitHub Desktop", "GitHub.GitHubDesktop", "desktop.github.com"),
    ("Developer", "WinSCP", "WinSCP.WinSCP", "winscp.net"),
    ("Utilities", "Dual Monitor Tools", "DualMonitorTools.DualMonitorTools", "dualmonitortool.sourceforge.net"),
    ("Utilities", "Figma", "Figma.Figma", "figma.com"),
]

VCREDISTS = [
    "Microsoft.VCRedist.2005.x86", "Microsoft.VCRedist.2005.x64",
    "Microsoft.VCRedist.2008.x86", "Microsoft.VCRedist.2008.x64",
    "Microsoft.VCRedist.2010.x86", "Microsoft.VCRedist.2010.x64",
    "Microsoft.VCRedist.2012.x86", "Microsoft.VCRedist.2012.x64",
    "Microsoft.VCRedist.2013.x86", "Microsoft.VCRedist.2013.x64",
    "Microsoft.VCRedist.2015+.x86", "Microsoft.VCRedist.2015+.x64",
]

COMMON = ["--source", "winget", "--accept-source-agreements", "--disable-interactivity"]
OK_HINTS = ("no available upgrade", "newer version", "already installed", "no applicable upgrade")
VCREDIST_TIMEOUT = 300  # seconds allowed per runtime before it is treated as stuck
PCT = re.compile(r"(\d{1,3})\s*%")
EXT = {"msi": "msi", "wix": "msi", "msix": "msix", "appx": "msix", "zip": "zip"}
ICON_DIR = os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"), "kernel", "icons")


def human(n):
    n = float(n)
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024


_winget = {}


def _package_version(path):
    folder = os.path.basename(os.path.dirname(path))
    parts = folder.split("_")
    digits = re.findall(r"\d+", parts[1]) if len(parts) > 1 else []
    return tuple(int(d) for d in digits)


def _find_winget():
    root = os.environ.get("ProgramFiles") or r"C:\Program Files"
    pattern = os.path.join(root, "WindowsApps", "Microsoft.DesktopAppInstaller_*_8wekyb3d8bbwe", "winget.exe")
    for path in sorted(glob.glob(pattern), key=_package_version, reverse=True):
        try:
            r = subprocess.run([path, "--version"], capture_output=True, text=True, timeout=20, creationflags=NOWIN)
        except (OSError, subprocess.SubprocessError):
            continue
        if r.returncode == 0 and r.stdout.strip():
            return path
    return shutil.which("winget")


def winget_path():
    if "path" not in _winget:
        _winget["path"] = _find_winget()
    return _winget["path"]


def _noise(s):
    if not s or set(s) <= set("-\\|/ "):
        return True
    return "█" in s or "▒" in s or bool(re.match(r"^\d+\s*%$", s)) or \
        bool(re.match(r"^[\d.]+\s*[KMG]?B\s*/\s*[\d.]+\s*[KMG]?B$", s))


def _kill_tree(p):
    """Kill winget and any installer it spawned (a stuck child keeps winget's output pipe open forever)."""
    try:
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], creationflags=NOWIN,
                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15)
    except Exception:
        try:
            p.kill()
        except Exception:
            pass


def winget(args, job=None, track=True, timeout=None):
    """Run winget with stdin closed (a hidden-console app has no valid stdin, which can stall it).
    With a timeout, a watchdog kills winget and its installer if it runs too long; the return code is then -1
    and the output ends with 'timed out'. Cancelling a job also kills the process, so Cancel works even while
    winget is silent."""
    exe = winget_path()
    if not exe:
        if job:
            job.log("winget was not found. Install 'App Installer' from the Microsoft Store.")
        return 1, ""
    p = subprocess.Popen([exe] + args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
                         creationflags=NOWIN)
    if job:
        job.proc = p
    state = {"timed_out": False}
    done = threading.Event()

    def watchdog():
        deadline = time.time() + timeout if timeout else None
        while not done.wait(0.5):
            if job and job.cancelled:
                _kill_tree(p)
                return
            if deadline and time.time() > deadline:
                state["timed_out"] = True
                _kill_tree(p)
                return

    if timeout or job:
        threading.Thread(target=watchdog, daemon=True).start()
    lines = []
    for raw in p.stdout:
        s = raw.strip()
        if job and job.cancelled:
            break
        if job and track:
            m = PCT.search(s)
            if m and ("█" in s or "▒" in s or s.endswith("%")):
                pct = min(int(m.group(1)), 100)
                if pct >= 100:
                    job.update(progress=-1, message="Installing…")
                else:
                    job.update(progress=pct / 100, message=f"Downloading · {pct}%")
            elif "starting package install" in s.lower():
                job.update(progress=-1, message="Installing…")
        if _noise(s):
            continue
        lines.append(s)
        if job:
            job.log("   " + s)
    p.wait()
    done.set()
    if state["timed_out"]:
        lines.append("timed out")
        return -1, "\n".join(lines)
    return p.returncode, "\n".join(lines)


def _ok(rc, text):
    return rc == 0 or any(h in text.lower() for h in OK_HINTS)


def _clean(v):
    """YAML values can come quoted ("160.0"); drop the quotes."""
    return (v or "").strip().strip("\"'")


def _version_key(v):
    return [int(x) if x.isdigit() else 0 for x in re.split(r"[.\-+_]", v)]


def _github_manifest(pkg_id):
    """Installer URL / hash straight from the winget-pkgs repository when winget itself is
    missing or not initialised yet (common on a fresh install)."""
    api = "https://api.github.com/repos/microsoft/winget-pkgs/contents/manifests/"
    parts = pkg_id.split(".")
    path = f"{parts[0][0].lower()}/" + "/".join(parts)
    for _ in range(4):
        data, _ = _get(api + path)
        if not data:
            return {}
        try:
            entries = json.loads(data)
        except ValueError:
            return {}
        installer = next((e for e in entries if e["name"].endswith(".installer.yaml")), None)
        if installer:
            text, _ = _get(installer["download_url"])
            break
        dirs = [e["name"] for e in entries if e["type"] == "dir"]
        if not dirs:
            return {}
        path += "/" + max(dirs, key=_version_key)
    else:
        return {}
    text = text.decode("utf-8", "replace") if text else ""
    version = re.search(r"^PackageVersion:\s*(\S+)", text, re.M)
    top_type = re.search(r"^InstallerType:\s*(\S+)", text, re.M)
    blocks = re.split(r"^\s*-\s+(?=Architecture:)", text, flags=re.M)[1:]
    chosen = next((b for b in blocks if re.search(r"Architecture:\s*x64", b)), blocks[0] if blocks else "")
    url = re.search(r"InstallerUrl:\s*(\S+)", chosen)
    if not url:
        return {}
    sha = re.search(r"InstallerSha256:\s*([0-9a-fA-F]{64})", chosen)
    kind = re.search(r"InstallerType:\s*(\S+)", chosen) or top_type
    return {"url": _clean(url.group(1)), "version": _clean(version.group(1)) if version else "",
            "sha": sha.group(1) if sha else None, "type": (kind.group(1) if kind else "").lower(),
            "home": None}


_latest_memo = {}


def _latest_ddu():
    """Newest DDU straight from wagnardsoft.com. The winget manifest trails the publisher by weeks."""
    page, _ = _get("https://www.wagnardsoft.com/display-driver-uninstaller-ddu")
    if not page:
        return {}
    found = re.findall(r"Download Display Driver Uninstaller \(DDU\) (\d+(?:\.\d+){3})", page.decode("utf-8", "replace"))
    if not found:
        return {}
    version = max(found, key=_version_key)
    url = f"https://www.wagnardsoft.com/DDU/download/DDU%20v{version}_setup.exe"
    if remote_size(url) < 100 * 1024:
        return {}
    return {"url": url, "version": version, "sha": None, "type": "exe", "home": "https://www.wagnardsoft.com"}


def _latest_nvidia_app():
    """NVIDIA App is not in winget; its download link is on NVIDIA's own page and changes with every release."""
    for page_url in ("https://www.nvidia.com/en-us/software/nvidia-app/", "https://www.nvidia.com/en-us/software/nvidia-app.md"):
        page, _ = _get(page_url)
        if not page:
            continue
        links = re.findall(r"https://[a-z]+\.download\.nvidia\.com/nvapp/client/(\d+(?:\.\d+)+)/(NVIDIA_app_v[\d.]+\.exe)",
                           page.decode("utf-8", "replace"))
        if links:
            version, name = max(links, key=lambda t: _version_key(t[0]))
            return {"url": f"https://us.download.nvidia.com/nvapp/client/{version}/{name}", "version": version,
                    "sha": None, "type": "exe", "home": "https://www.nvidia.com/en-us/software/nvidia-app/"}
    return {}


def _latest_cleartype_tuner():
    """Better ClearType Tuner is a portable zip on GitHub, with no winget package: read its newest release."""
    repo = "bp2008/BetterClearTypeTuner"
    data, _ = _get(f"https://api.github.com/repos/{repo}/releases/latest")
    if not data:
        return {}
    try:
        release = json.loads(data.decode("utf-8", "replace"))
    except ValueError:
        return {}
    for asset in release.get("assets") or []:
        if re.fullmatch(r"BetterClearTypeTuner.*\.zip", asset.get("name", ""), re.I) and asset.get("browser_download_url"):
            return {"url": asset["browser_download_url"], "version": re.sub(r"^v", "", release.get("tag_name", "")),
                    "size": asset.get("size") or 0, "sha": None, "type": "zip", "home": f"https://github.com/{repo}"}
    return {}


def _wireless_battery_from_api(repo):
    data, _ = _get(f"https://api.github.com/repos/{repo}/releases?per_page=10")
    if not data:
        return {}
    try:
        releases = json.loads(data.decode("utf-8", "replace"))
    except ValueError:
        return {}
    if not isinstance(releases, list):
        return {}
    best = {}
    for release in releases:
        if release.get("draft") or release.get("prerelease"):
            continue
        for asset in release.get("assets") or []:
            if re.fullmatch(r"[\w.]+-Setup-[\w.]+\.exe", asset.get("name", ""), re.I) and asset.get("browser_download_url"):
                version = re.sub(r"^v", "", release.get("tag_name", ""))
                if not best or _version_key(version) > _version_key(best["version"]):
                    best = {"url": asset["browser_download_url"], "version": version, "size": asset.get("size") or 0,
                            "sha": None, "type": "exe", "home": f"https://github.com/{repo}"}
    return best


def _wireless_battery_from_redirect(repo):
    try:
        req = urllib.request.Request(f"https://github.com/{repo}/releases/latest", method="HEAD",
                                     headers={"User-Agent": "Mozilla/5.0 kernel/1.0"})
        with _open(req, timeout=20) as r:
            final = r.geturl()
    except Exception:
        return {}
    m = re.search(r"/releases/tag/([^/?#]+)", final)
    if not m:
        return {}
    tag = unquote(m.group(1))
    version = re.sub(r"^v", "", tag)
    page, _ = _get(f"https://github.com/{repo}/releases/expanded_assets/{tag}")
    link = re.search(r'href="(/[^"]*/releases/download/[^"/]+/[\w.]+-Setup-[\w.]+\.exe)"', page.decode("utf-8", "replace") if page else "")
    if not link:
        return {}
    url = "https://github.com" + link.group(1)
    size = remote_size(url)
    if size < 100 * 1024:
        return {}
    return {"url": url, "version": version, "size": size, "sha": None, "type": "exe", "home": f"https://github.com/{repo}"}


def _latest_wireless_battery():
    repo = "krisgfx9/Wireless-Device-Battery-Monitor"
    return _wireless_battery_from_api(repo) or _wireless_battery_from_redirect(repo)


def _latest_dual_monitor_tools():
    project = "dualmonitortool"
    feed, _ = _get(f"https://sourceforge.net/projects/{project}/rss?path=/")
    found = []
    for path in re.findall(rf"/projects/{project}/files/([^<\s\"]+?\.msi)/download", feed.decode("utf-8", "replace") if feed else ""):
        version = re.search(r"(\d+(?:\.\d+)+)", os.path.basename(unquote(path)))
        if version:
            found.append((version.group(1), unquote(path)))
    if not found:
        return {}
    version, path = max(found, key=lambda t: _version_key(t[0]))
    url = f"https://downloads.sourceforge.net/project/{project}/" + quote(path)
    return {"url": url, "version": version, "sha": None, "type": "msi", "home": f"https://{project}.sourceforge.net/"}


LATEST = {"Wagnardsoft.DisplayDriverUninstaller": _latest_ddu, "Nvidia.NvidiaApp": _latest_nvidia_app,
          "bp2008.BetterClearTypeTuner": _latest_cleartype_tuner,
          "krisgfx9.WirelessBattery": _latest_wireless_battery,
          "DualMonitorTools.DualMonitorTools": _latest_dual_monitor_tools}
NO_WINGET = {"Nvidia.NvidiaApp", "bp2008.BetterClearTypeTuner", "krisgfx9.WirelessBattery", "DualMonitorTools.DualMonitorTools"}


class BlockedHost(Exception):
    pass


class _GuardRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urlparse(newurl).scheme != "https":
            raise BlockedHost(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _open_guarded(req, timeout=30):
    opener = urllib.request.build_opener(urllib.request.HTTPSHandler(context=_SSL), _GuardRedirect())
    return opener.open(req, timeout=timeout)


def _signature(path):
    script = ('$s = Get-AuthenticodeSignature -LiteralPath $env:KERNEL_VERIFY; '
              '"$($s.Status)|$($s.SignerCertificate.Subject)|$($s.StatusMessage -replace \'\\s+\', \' \')"')
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
                           capture_output=True, text=True, timeout=90, env=dict(os.environ, KERNEL_VERIFY=path),
                           creationflags=NOWIN)
    except (OSError, subprocess.SubprocessError):
        return "Unknown", "", ""
    lines = (r.stdout or "").strip().splitlines()
    status, _, rest = (lines[-1] if lines else "").partition("|")
    subject, _, detail = rest.partition("|")
    name = re.search(r'CN=("[^"]+"|[^,]+)', subject)
    return status.strip() or "Unknown", (name.group(1).strip('"') if name else ""), detail.strip()


def _verified(job, path, hash_ok):
    name = os.path.basename(path)
    if hash_ok:
        job.log(f"   Verified {name}: it matches the winget manifest hash")
        return True
    status, signer, detail = _signature(path)
    for _ in range(3):
        if status != "UnknownError":
            break
        time.sleep(2)
        status, signer, detail = _signature(path)
    if status == "Valid":
        job.log(f"   Verified {name}: valid digital signature from {signer}")
        return True
    job.fail_msg = "Blocked: no matching hash and no valid signature"
    why = f" ({detail})" if detail else ""
    job.log(f"   Blocked {name}: signature status is {status}{why} and there is no matching manifest hash, so the file was deleted")
    return False


def _resolve_latest(pkg_id):
    fn = LATEST.get(pkg_id)
    if not fn:
        return {}
    hit = _latest_memo.get(pkg_id)
    if hit and time.time() - hit[0] < 600:
        return hit[1]
    try:
        result = fn() or {}
    except Exception:
        result = {}
    _latest_memo[pkg_id] = (time.time(), result)
    return result


def show(pkg_id):
    """Read the publisher installer URL / hash / homepage from the winget manifest."""
    if pkg_id in DIRECT:
        return _direct(DIRECT[pkg_id])
    latest = _resolve_latest(pkg_id)
    if latest:
        return latest
    if pkg_id in NO_WINGET:
        return {}
    rc, text = winget(["show", "--id", pkg_id, "-e", "--source", "winget",
                       "--accept-source-agreements"]) if winget_path() else (1, "")
    if rc != 0:
        return _github_manifest(pkg_id)

    def grab(pattern):
        m = re.search(pattern, text, re.I | re.M)
        return m.group(1) if m else None
    return {
        "url": _clean(grab(r"Installer Url:\s*(\S+)")) or None,
        "version": _clean(grab(r"^Version:\s*(\S+)")) or None,
        "sha": grab(r"Installer SHA256:\s*([0-9a-f]{64})"),
        "type": (grab(r"Installer Type:\s*(\S+)") or "").lower(),
        "home": grab(r"Homepage:\s*(\S+)") or grab(r"Publisher Url:\s*(\S+)"),
    }


def _direct(url):
    try:
        req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "Mozilla/5.0 kernel/1.0"})
        with _open(req, timeout=20) as r:
            final = r.geturl()
    except Exception:
        return {}
    m = re.search(r"(\d+(?:[_.]\d+)+)", unquote(os.path.basename(urlparse(final).path)))
    version = m.group(1).replace("_", ".") if m else ""
    return {"url": final, "version": version, "sha": None, "type": "exe", "home": None}


def _headers(url):
    ua = "Wget/1.21" if "sourceforge.net" in (urlparse(url).hostname or "") else "Mozilla/5.0 kernel/1.0"
    return {"User-Agent": ua}


def _github_size(url):
    """Size of a GitHub release asset from the releases API, for hosts that hide Content-Length from HEAD/ranged requests."""
    m = re.match(r"https://github\.com/([^/]+)/([^/]+)/releases/download/([^/]+)/([^/?#]+)", url)
    if not m:
        return 0
    owner, repo, tag, name = (unquote(g) for g in m.groups())
    data, _ = _get(f"https://api.github.com/repos/{owner}/{repo}/releases/tags/{tag}")
    try:
        for asset in json.loads(data.decode("utf-8", "replace")).get("assets") or []:
            if asset.get("name") == name:
                return int(asset.get("size") or 0)
    except (ValueError, AttributeError, TypeError):
        pass
    return 0


def remote_size(url):
    """Installer size in bytes without downloading it: HEAD, a 1-byte ranged GET, a plain GET whose body is never
    read, and finally the GitHub releases API for GitHub downloads."""
    for method, extra in (("HEAD", {}), ("GET", {"Range": "bytes=0-0"}), ("GET", {})):
        try:
            req = urllib.request.Request(url, method=method, headers={**_headers(url), **extra})
            with _open(req, timeout=15) as r:
                if "text/html" in r.headers.get("Content-Type", ""):
                    continue
                rng = r.headers.get("Content-Range", "")
                if "/" in rng and rng.rsplit("/", 1)[1].isdigit():
                    return int(rng.rsplit("/", 1)[1])
                n = int(r.headers.get("Content-Length") or 0)
                if n > 1:
                    return n
        except Exception:
            continue
    return _github_size(url)


INFO_FILE = os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"), "kernel", "info.json")
INFO_TTL = 2 * 3600
_info_lock = threading.Lock()
_sources_lock = threading.Lock()
_sources_done = False


def _update_sources():
    try:
        winget(["source", "update", "--name", "winget"], track=False)
    except Exception:
        pass


def refresh_sources():
    """Once per run, refresh winget's package index in the background. Lookups never wait for it: the first ones
    may still see the old index, later ones (and the next launch) see the fresh one."""
    global _sources_done
    with _sources_lock:
        if _sources_done or not winget_path():
            return
        _sources_done = True
    threading.Thread(target=_update_sources, daemon=True).start()


def _info_cache():
    try:
        with open(INFO_FILE, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def info(pkg_id, refresh=False):
    """(version, size_bytes, source_url) of the installer that Download would fetch.
    Cached for 2 hours, but an unknown size is retried after a few minutes."""
    with _info_lock:
        hit = _info_cache().get(pkg_id)
    if hit and not refresh and hit.get("url"):
        age = time.time() - hit["t"]
        if age < (INFO_TTL if hit["size"] else 300):
            return _clean(hit["version"]), hit["size"], hit["url"]
    refresh_sources()
    data = show(pkg_id) or show(pkg_id)
    version = _clean(data.get("version"))
    url = _clean(data.get("url"))
    size = int(data.get("size") or 0) or (remote_size(url) if url else 0)
    if size < 2048:
        size = 0
    if version and url:
        with _info_lock:
            cache = _info_cache()
            cache[pkg_id] = {"version": version, "size": size, "url": url, "t": time.time()}
            os.makedirs(os.path.dirname(INFO_FILE), exist_ok=True)
            with open(INFO_FILE, "w", encoding="utf-8") as f:
                json.dump(cache, f)
    elif hit:
        return hit["version"], hit["size"], hit.get("url", "")
    return version, size, url


def fetch_file(url, dest_dir, sha, kind, job):
    os.makedirs(dest_dir, exist_ok=True)
    name = safe_name(unquote(os.path.basename(urlparse(url).path)))
    if "." not in name:
        name += "." + EXT.get(kind, "exe")
    final = os.path.join(dest_dir, name)
    part = final + ".part"
    req = urllib.request.Request(url, headers=_headers(url))
    ok = False
    try:
        with _open_guarded(req) as r, open(part, "wb") as f:
            if "text/html" in r.headers.get("Content-Type", ""):
                raise RuntimeError("The publisher returned a web page instead of the installer")
            total = int(r.headers.get("Content-Length") or 0)
            h = hashlib.sha256()
            done = last_done = 0
            last = time.monotonic()
            speed = 0.0
            while not job.cancelled:
                chunk = r.read(262144)
                if not chunk:
                    break
                f.write(chunk)
                h.update(chunk)
                done += len(chunk)
                now = time.monotonic()
                if now - last >= 0.25:
                    speed = (done - last_done) / (now - last)
                    last, last_done = now, done
                    size = f"{human(done)} of {human(total)}" if total else human(done)
                    pct = f"{done * 100 // total}% · " if total else ""
                    job.update(progress=done / total if total else -1,
                               message=f"{pct}{size} · {human(speed)}/s")
        if job.cancelled:
            return False
        stale = bool(sha) and h.hexdigest().lower() != sha.lower()
        if stale:
            job.log(f"   Note: {name} is newer than the winget manifest (its hash is out of date), so its signature decides")
        os.replace(part, final)
        job.hash_ok = bool(sha) and not stale
        if not (kind == "zip" or name.lower().endswith(".zip")) and not _verified(job, final, job.hash_ok):
            try:
                os.remove(final)
            except OSError:
                pass
            return False
        job.path, job.size = final, done
        job.done_msg = f"Saved · {human(done)}" + (" · latest from publisher" if stale else "")
        ok = True
        return True
    except BlockedHost as ex:
        job.fail_msg = "Blocked: a redirect left HTTPS"
        job.log(f"   Blocked a redirect to a non-HTTPS address: {ex}")
        return False
    finally:
        if not ok and os.path.exists(part):
            try:
                os.remove(part)
            except OSError:
                pass


def download(pkg_id, dest, job):
    job.update(progress=-1, message="Looking up publisher download…")
    info = show(pkg_id)
    if job.cancelled:
        return False
    if info.get("url"):
        job.log(f"Downloading {pkg_id} from {urlparse(info['url']).hostname}")
        return fetch_file(info["url"], dest, info.get("sha"), info.get("type"), job)
    job.log(f"No direct URL for {pkg_id}, using winget download")
    rc, text = winget(["download", "--id", pkg_id, "-e", "-d", dest,
                       "--accept-package-agreements"] + COMMON, job)
    if _ok(rc, text):
        job.path, job.done_msg = dest, "Saved"
        return True
    job.fail_msg = f"Failed (exit {rc})"
    return False


def install(pkg_id, job):
    if pkg_id in DIRECT or pkg_id in NO_WINGET or _resolve_latest(pkg_id):
        return install_direct(pkg_id, job)
    job.update(progress=-1, message="Starting…")
    job.log(f"Installing {pkg_id}")
    rc, text = winget(["install", "--id", pkg_id, "-e", "--interactive",
                       "--accept-package-agreements"] + COMMON, job)
    if job.cancelled:
        return False
    if not _ok(rc, text) and "hash" in text.lower():
        job.log("   Manifest hash is out of date, fetching the publisher's current installer and checking its signature")
        return install_direct(pkg_id, job)
    ok = _ok(rc, text)
    job.done_msg, job.fail_msg = "Installed", f"Failed (exit {rc})"
    return ok


def _unpack_portable(pkg_id, job):
    """A portable app shipped as a zip: extract it under Program Files\\Kernel\\apps and open its program."""
    import zipfile
    name = safe_name(pkg_id.split(".")[-1])
    target = os.path.join(secure_dir("apps"), name)
    job.update(progress=-1, message="Extracting…")
    try:
        os.makedirs(target, exist_ok=True)
        with zipfile.ZipFile(job.path) as z:
            z.extractall(target)
    except (zipfile.BadZipFile, OSError):
        job.fail_msg = "Could not extract the download"
        return False
    exes = [os.path.join(root, f) for root, _, files in os.walk(target) for f in files if f.lower().endswith(".exe")]
    if not exes:
        job.fail_msg = "The download has no program inside"
        return False
    exe = sorted(exes, key=lambda x: ("arm64" in x.lower(), len(x)))[0]
    if getattr(job, "hash_ok", False):
        job.log(f"   Verified {os.path.basename(exe)}: it came from a zip that matches the winget manifest hash")
    elif not _verified(job, exe, False):
        shutil.rmtree(target, ignore_errors=True)
        return False
    os.startfile(exe)
    job.done_msg = "Extracted and opened"
    job.log(f"   Extracted to {target}")
    return True


def install_direct(pkg_id, job):
    job.update(progress=-1, message="Looking up publisher download?")
    info = show(pkg_id)
    if not info.get("url"):
        job.fail_msg = "Could not reach the publisher"
        return False
    dest = secure_dir("installers")
    purge_old(dest)
    if not fetch_file(info["url"], dest, info.get("sha"), info.get("type") or "exe", job):
        return False
    if info.get("type") == "zip":
        return _unpack_portable(pkg_id, job)
    job.update(progress=-1, message="Launching installer?")
    os.startfile(job.path)
    job.done_msg = "Installer opened"
    return True


def norm(text):
    return re.sub(r"[^a-z0-9]", "", str(text).lower())


def uninstall_names():
    """Every DisplayName currently listed under the Windows Uninstall keys."""
    import winreg
    names = []
    for hive, path in ((winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
                       (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
                       (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Uninstall")):
        try:
            key = winreg.OpenKey(hive, path)
        except OSError:
            continue
        with key:
            for i in range(winreg.QueryInfoKey(key)[0]):
                try:
                    with winreg.OpenKey(key, winreg.EnumKey(key, i)) as sub:
                        names.append(str(winreg.QueryValueEx(sub, "DisplayName")[0]))
                except OSError:
                    continue
    return names


_DECORATION = re.compile(r"(x64|x86|64bit|32bit|enus|en|\d[\d.]*)*")


def name_matches(display_name, catalog_name):
    """True when a DisplayName is the catalog app itself: the same name, optionally followed by version or
    architecture decoration ("Mozilla Firefox (x64 en-US)"). A different app that merely starts the same does not match."""
    a, b = norm(display_name), norm(catalog_name)
    return len(b) >= 3 and a.startswith(b) and bool(_DECORATION.fullmatch(a[len(b):]))


def is_present(catalog_name):
    try:
        return any(name_matches(n, catalog_name) for n in uninstall_names())
    except Exception:
        return False


_ALIASES = {"Microsoft.VisualStudioCode": {"code"}, "Valve.Steam": {"steam"}}
_KEEP = {"Valve.Steam": ("steamapps",)}
_HOME_DIRS = {"Microsoft.VisualStudioCode": (".vscode",)}


def _candidates(pkg_id, name):
    parts = {norm(name), norm(pkg_id.split(".")[-1])} | _ALIASES.get(pkg_id, set())
    return {c for c in parts if len(c) >= 3 and not c.isdigit()}


def _env(name):
    return os.environ.get(name) or ""


def _is_link(path):
    try:
        return os.path.islink(path) or bool(os.lstat(path).st_file_attributes & 0x400)
    except (OSError, AttributeError):
        return False


def _rmtree(path, keep=()):
    """Delete a folder (never following links). With `keep`, those sub-folders survive and so does their parent."""
    if not os.path.lexists(path):
        return False
    if _is_link(path):
        try:
            os.rmdir(path)
        except OSError:
            pass
        return True
    import stat

    def clear(func, target, _err):
        try:
            os.chmod(target, stat.S_IWRITE)
            func(target)
        except OSError:
            pass
    keep = {k.lower() for k in keep}
    if keep:
        for entry in os.listdir(path):
            if entry.lower() not in keep:
                _rmtree(os.path.join(path, entry))
        return True
    try:
        shutil.rmtree(path, onexc=clear)
    except TypeError:
        shutil.rmtree(path, onerror=clear)
    return True


def _protected_roots():
    home = _env("USERPROFILE")
    roots = [_env("SystemRoot"), _env("ProgramFiles"), _env("ProgramFiles(x86)"), _env("ProgramW6432"), _env("ProgramData"),
             home, _env("APPDATA"), _env("LOCALAPPDATA"), os.path.join(_env("LOCALAPPDATA"), "Programs"),
             os.path.join(home, "AppData"), os.path.join(home, "AppData", "LocalLow"), os.path.join(home, "Desktop"),
             os.path.join(home, "Documents"), os.path.join(home, "Downloads"), os.path.dirname(home)]
    return {os.path.normcase(os.path.abspath(r)) for r in roots if r}


def _allowed_install_roots():
    return [r for r in (_env("ProgramFiles"), _env("ProgramFiles(x86)"), _env("ProgramW6432"), _env("LOCALAPPDATA"),
                        _env("APPDATA"), _env("ProgramData")) if r]


def _inside(path, roots):
    p = os.path.normcase(os.path.abspath(path))
    return any(p.startswith(os.path.normcase(os.path.abspath(r)).rstrip("\\") + "\\") for r in roots)


def purge(pkg_id, name, location="", log=lambda text: None):
    """Remove an uninstalled app's leftovers: its install folder, its AppData / ProgramData folders, shortcuts,
    registry keys and startup entries. Returns what was removed."""
    removed = []
    cands = _candidates(pkg_id, name)
    publisher = norm(pkg_id.split(".")[0]) if "." in pkg_id else ""
    keep = _KEEP.get(pkg_id, ())
    protected = _protected_roots()

    def drop(path, why):
        p = os.path.normcase(os.path.abspath(path))
        if p in protected or len(p) <= 3 or not os.path.lexists(path):
            return
        try:
            _rmtree(path, keep)
            removed.append(path)
            log(f"   Removed {path}")
        except OSError:
            log(f"   Could not remove {path}")

    if location and os.path.isdir(location) and _inside(location, _allowed_install_roots()):
        drop(location, "install folder")
    base = os.path.join(_env("LOCALAPPDATA"), "Programs")
    for root in (_env("APPDATA"), _env("LOCALAPPDATA"), _env("ProgramData"), base, _env("ProgramFiles"), _env("ProgramFiles(x86)")):
        if not root or not os.path.isdir(root):
            continue
        try:
            entries = os.listdir(root)
        except OSError:
            continue
        for entry in entries:
            path = os.path.join(root, entry)
            if not os.path.isdir(path):
                continue
            if norm(entry) in cands:
                drop(path, "app data")
            elif publisher and norm(entry) == publisher and cands:
                try:
                    for sub in os.listdir(path):
                        if norm(sub) in cands:
                            drop(os.path.join(path, sub), "app data")
                    if not os.listdir(path):
                        os.rmdir(path)
                except OSError:
                    pass
    for hidden in _HOME_DIRS.get(pkg_id, ()):
        drop(os.path.join(_env("USERPROFILE"), hidden), "home folder")
    shortcut_dirs = [os.path.join(_env("APPDATA"), "Microsoft", "Windows", "Start Menu", "Programs"),
                     os.path.join(_env("ProgramData"), "Microsoft", "Windows", "Start Menu", "Programs"),
                     os.path.join(_env("USERPROFILE"), "Desktop"), os.path.join(_env("PUBLIC"), "Desktop")]
    for folder in shortcut_dirs:
        if not folder or not os.path.isdir(folder):
            continue
        for entry in os.listdir(folder):
            stem = entry[:-4] if entry.lower().endswith(".lnk") else entry
            if norm(stem) in cands:
                path = os.path.join(folder, entry)
                try:
                    if os.path.isdir(path):
                        drop(path, "shortcut folder")
                    else:
                        os.remove(path)
                        removed.append(path)
                        log(f"   Removed {path}")
                except OSError:
                    pass
    try:
        import winreg
        for hive, base_key in ((winreg.HKEY_CURRENT_USER, r"Software"), (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE"),
                               (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node")):
            for parent in [base_key] + [base_key + "\\" + p for p in _subkeys(hive, base_key) if norm(p) == publisher and publisher]:
                for sub in _subkeys(hive, parent):
                    if norm(sub) in cands and norm(sub) not in ("microsoft", "classes", "policies", "wow6432node"):
                        if _delete_key(hive, parent + "\\" + sub):
                            removed.append(f"registry {parent}\\{sub}")
                            log(f"   Removed registry key {parent}\\{sub}")
        for hive, run in ((winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run"),
                          (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Run")):
            try:
                with winreg.OpenKey(hive, run, 0, winreg.KEY_READ | winreg.KEY_SET_VALUE) as key:
                    values = [winreg.EnumValue(key, i)[0] for i in range(winreg.QueryInfoKey(key)[1])]
                    for value in values:
                        if norm(value) in cands:
                            winreg.DeleteValue(key, value)
                            removed.append(f"startup entry {value}")
                            log(f"   Removed startup entry {value}")
            except OSError:
                pass
    except ImportError:
        pass
    cache = secure_dir("installers")
    if os.path.isdir(cache):
        for entry in os.listdir(cache):
            if any(c in norm(entry) for c in cands):
                try:
                    os.remove(os.path.join(cache, entry))
                except OSError:
                    pass
    return removed


def _subkeys(hive, path):
    import winreg
    try:
        with winreg.OpenKey(hive, path) as key:
            return [winreg.EnumKey(key, i) for i in range(winreg.QueryInfoKey(key)[0])]
    except OSError:
        return []


def _delete_key(hive, path):
    """Delete a registry key with everything under it."""
    import winreg
    for child in _subkeys(hive, path):
        _delete_key(hive, path + "\\" + child)
    try:
        winreg.DeleteKey(hive, path)
        return True
    except OSError:
        return False


def vcredists_complete():
    """True when every runtime in VCREDISTS is installed. Driven by the VCREDISTS list itself, so a redist added
    to that list later is checked automatically. Ids look like Microsoft.VCRedist.<version>.<arch>; '2015+' is
    the shared 2015-2022 runtime, which Windows lists as '2015-2022' or 'v14'."""
    names = [n.lower() for n in uninstall_names() if "visual c++" in n.lower()]

    def arch_ok(n, arch):
        if arch == "x64":
            return "x64" in n
        if arch == "x86":  # the 2005 x86 runtime has no arch in its name at all
            return "x86" in n or not ("x64" in n or "arm" in n)
        return arch in n

    for pkg in VCREDISTS:
        parts = pkg.split(".")
        version, arch = parts[2], parts[3].lower()
        if version.endswith("+"):
            tags = ("2015", "2017", "2019", "2022", "v14")
        else:
            tags = (version,)
        if not any(any(t in n for t in tags) and arch_ok(n, arch) for n in names):
            return False
    return True


def vcredists(job):
    """Install missing C++ redistributables and repair the ones already present."""
    failed = 0
    for n, pkg in enumerate(VCREDISTS):
        if job.cancelled:
            return False
        job.update(progress=n / len(VCREDISTS), message=f"{pkg.split('.', 2)[2]} ({n + 1}/{len(VCREDISTS)})")
        rc, _ = winget(["list", "--id", pkg, "-e", "--accept-source-agreements"], job, False)
        if rc == 0:
            job.log(f"{pkg}: installed, repairing")
            rc, text = winget(["repair", "--id", pkg, "-e", "--accept-package-agreements"] + COMMON,
                              job, False, timeout=VCREDIST_TIMEOUT)
            if rc == -1 and text.endswith("timed out") and not job.cancelled:
                # The runtime is installed and in use (Kernel itself runs on the 2015+ one), so a repair can
                # wait forever for files to be released. It is present, so move on instead of hanging.
                job.log(f"   repair timed out, {pkg} is installed and in use - skipped")
                continue
            if not _ok(rc, text) and not job.cancelled:
                rc, text = winget(["install", "--id", pkg, "-e", "--force", "--silent",
                                   "--accept-package-agreements"] + COMMON, job, False,
                                  timeout=VCREDIST_TIMEOUT)
        else:
            job.log(f"{pkg}: missing, installing")
            rc, text = winget(["install", "--id", pkg, "-e", "--silent",
                               "--accept-package-agreements"] + COMMON, job, False,
                              timeout=VCREDIST_TIMEOUT)
        if not _ok(rc, text) and not job.cancelled:
            failed += 1
            job.log(f"   failed (exit {rc})")
    if job.cancelled:
        return False
    job.done_msg = "All installed and repaired"
    job.fail_msg = f"{failed} package(s) failed"
    return failed == 0


def search(query, limit=25):
    """Return [(name, id, version)] from the winget source."""
    rc, text = winget(["search", query, "--source", "winget", "--accept-source-agreements"])
    lines = text.splitlines()
    head = next((i for i, l in enumerate(lines) if l.startswith("Name") and "Id" in l), None)
    if head is None:
        return []
    h = lines[head]
    i_id, i_ver = h.index("Id"), h.index("Version")
    out = []
    for l in lines[head + 1:]:
        if len(l) <= i_ver:
            continue
        ver = l[i_ver:].split()
        out.append((l[:i_id].strip(), l[i_id:i_ver].strip(), ver[0] if ver else ""))
        if len(out) >= limit:
            break
    return out


def _get(url, timeout=12, limit=2_000_000):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 kernel/1.0"})
        with _open(req, timeout=timeout) as r:
            return r.read(limit), r.headers.get("Content-Type", "")
    except Exception:
        return None, ""


def _image_px(data):
    """Largest side in pixels of a PNG / ICO / GIF / JPEG, read from the header (0 if unknown)."""
    try:
        if data[:8] == b"\x89PNG\r\n\x1a\n":
            return max(struct.unpack(">II", data[16:24]))
        if data[:4] == b"\x00\x00\x01\x00":
            count = struct.unpack("<H", data[4:6])[0]
            return max((data[6 + 16 * i] or 256) for i in range(count))
        if data[:3] == b"GIF":
            return max(struct.unpack("<HH", data[6:10]))
        if data[:2] == b"\xff\xd8":
            i = 2
            while i + 9 < len(data):
                if data[i] != 0xFF:
                    i += 1
                    continue
                marker = data[i + 1]
                if marker in (0xC0, 0xC1, 0xC2):
                    h, w = struct.unpack(">HH", data[i + 5:i + 9])
                    return max(h, w)
                i += 2 + struct.unpack(">H", data[i + 2:i + 4])[0]
    except Exception:
        pass
    return 0


def _site_icons(domain):
    """Icon URLs the site offers (page links, web app manifest, apple-touch defaults), biggest first."""
    from urllib.parse import urljoin
    base = f"https://{domain}/"
    data, _ = _get(base, limit=400_000)
    html = data.decode("utf-8", "replace") if data else ""
    found = {}

    def add(url, score):
        found[url] = max(score, found.get(url, 0))

    manifest = None
    for tag in re.findall(r"<link\b[^>]*>", html, re.I):
        rel = re.search(r'rel=["\']([^"\']+)["\']', tag, re.I)
        href = re.search(r'href=["\']([^"\']+)["\']', tag, re.I)
        if not rel or not href:
            continue
        kind = rel.group(1).lower()
        if "manifest" in kind:
            manifest = urljoin(base, href.group(1))
            continue
        if "icon" not in kind or href.group(1).lower().split("?")[0].endswith(".svg"):
            continue
        sz = re.search(r'sizes=["\'](\d+)x', tag, re.I)
        add(urljoin(base, href.group(1)), (int(sz.group(1)) if sz else 0) + (1000 if "apple-touch" in kind else 0))
    if manifest:
        mdata, _ = _get(manifest, limit=200_000)
        try:
            for icon in json.loads(mdata.decode("utf-8", "replace")).get("icons", []):
                src = icon.get("src", "")
                if src.lower().split("?")[0].endswith(".svg"):
                    continue
                biggest = max([int(n) for n in re.findall(r"(\d+)x\d+", icon.get("sizes", ""))] or [0])
                add(urljoin(manifest, src), biggest + 1500)
        except Exception:
            pass
    add(urljoin(base, "/apple-touch-icon.png"), 1000)
    add(urljoin(base, "/apple-touch-icon-precomposed.png"), 900)
    return [u for u, _ in sorted(found.items(), key=lambda x: -x[1])]


def _valid_image(data, ctype):
    return bool(data) and len(data) > 120 and ("image" in ctype or data[:4] in (b"\x89PNG", b"\x00\x00\x01\x00")
                                               or data[:3] == b"GIF" or data[:2] == b"\xff\xd8")


def icon_bytes(key, domain=None, google_only=False):
    """Official icon for an app, cached on disk: the site's own icon first, then Google's favicon cache."""
    os.makedirs(ICON_DIR, exist_ok=True)
    path = os.path.join(ICON_DIR, re.sub(r"[^\w.+-]", "_", key) + ".v4.img")
    if google_only and os.path.exists(path):
        os.remove(path)
    if os.path.exists(path):
        with open(path, "rb") as f:
            return f.read()
    if not domain:
        home = show(key).get("home")
        domain = urlparse(home).hostname if home else None
    guess = key.split(".")[0].lower() + ".com" if "." in key else None
    if not domain:
        domain = guess
    if not domain:
        return None
    data, best = None, 0
    for url in ([] if google_only else _site_icons(domain)[:6]):
        d, ct = _get(url)
        if _valid_image(d, ct):
            px = _image_px(d)
            if px > best:
                data, best = d, px
            if best >= 128:
                break
    if best < 96:
        d, _ = _get("https://t1.gstatic.com/faviconV2?client=SOCIAL&type=FAVICON&fallback_opts=TYPE,SIZE,URL"
                    f"&url=https://{domain}&size=256")
        if d and len(d) > 120 and _image_px(d) > best:
            data = d
    if not data:
        return None
    with open(path, "wb") as f:
        f.write(data)
    return data


