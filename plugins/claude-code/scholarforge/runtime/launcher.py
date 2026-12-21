#!/usr/bin/env python3
"""ScholarForge runtime installer and plain launcher (standard library only).

Creates a private virtual environment on first use, installs ScholarForge into it
(bundled wheel if present, otherwise the pinned release from PyPI, or the path in
SCHOLARFORGE_PACKAGE), then runs the MCP server over stdio. The plugins do not start
this file directly: they start ``scholarforge`` / ``scholarforge.cmd``, which fetch a
private Python and run ``proxy.py``; the proxy calls ``ensure_runtime`` in the background.

    python launcher.py            run the MCP server (installs on first run)
    python launcher.py --setup    install/repair the runtime and print a status line
    python launcher.py --where    print the runtime location

stdout is reserved for the MCP protocol: all messages go to stderr.
"""

import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

MIN_PYTHON = (3, 12)  # the pinned NumPy/SciPy/contourpy in constraints.txt require 3.12
HERE = Path(__file__).resolve().parent
PLUGIN_ROOT = HERE.parent


on_log = None  # optional callback (the proxy shows the current step to the assistant)


def log(msg):
    sys.stderr.write("[scholarforge-launcher] " + msg + "\n")
    sys.stderr.flush()
    if on_log is not None:
        on_log(msg)


def plugin_version():
    if os.environ.get("SCHOLARFORGE_RUNTIME_VERSION"):
        return os.environ["SCHOLARFORGE_RUNTIME_VERSION"]
    for manifest in (PLUGIN_ROOT / ".claude-plugin" / "plugin.json", PLUGIN_ROOT / ".codex-plugin" / "plugin.json"):
        if manifest.exists():
            try:
                return json.loads(manifest.read_text(encoding="utf-8")).get("version", "0.0.0")
            except ValueError:
                pass
    return "0.0.0"


def runtime_root():
    explicit = os.environ.get("SCHOLARFORGE_RUNTIME_DIR") or os.environ.get("CLAUDE_PLUGIN_DATA")
    if explicit:
        return Path(explicit) / "runtime"
    if os.name == "nt":
        base = Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local"))
        return base / "ScholarForge" / "runtime"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "ScholarForge" / "runtime"
    return Path(os.environ.get("XDG_DATA_HOME") or (Path.home() / ".local" / "share")) / "ScholarForge" / "runtime"


WIN_PATH_LIMIT = 259  # Windows' MAX_PATH (260) without the terminating NUL
SITE_PACKAGES_DEPTH = 120  # room kept below site-packages: the deepest file pip writes there (a SciPy test .pyc) is 105


def long_paths_enabled():
    """Windows 10+ lifts the 260-character path limit for long-path-aware programs, Python among them, when
    this registry value is 1. It is 0 by default, and changing it needs administrator rights."""
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\FileSystem") as key:
            return winreg.QueryValueEx(key, "LongPathsEnabled")[0] == 1
    except (ImportError, OSError):
        return False


def hits_path_limit(venv, windows=None, long_paths=None):
    """True on Windows without long paths when a file pip writes below this environment's site-packages may pass
    the 260-character limit."""
    if not (os.name == "nt" if windows is None else windows):
        return False
    if len(str(venv / "Lib" / "site-packages")) + 1 + SITE_PACKAGES_DEPTH <= WIN_PATH_LIMIT:
        return False
    return not (long_paths_enabled() if long_paths is None else long_paths)


def venv_dir(root, version, windows=None, long_paths=None):
    """One environment per plugin version and Python minor version (a new private Python gets a new one).

    On Windows without long paths pip fails half-way once a file's path passes 260 characters. When the
    environment's site-packages would leave less than SITE_PACKAGES_DEPTH characters (a deeply nested plugin
    data folder), the environment goes to a short folder under %LOCALAPPDATA% instead, one per original location.
    The private Python stays in ``root``: unpacking it needs 119 characters below it, 22 fewer than this environment.
    """
    venv = root / ("venv-%s-py%d%d" % (version, sys.version_info[0], sys.version_info[1]))
    return short_root(root) / venv.name if hits_path_limit(venv, windows, long_paths) else venv


def short_root(root):
    """The short folder on Windows that stands in for a runtime folder which is too deep (see venv_dir)."""
    import hashlib

    base = Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local"))
    return base / "ScholarForge" / "rt" / hashlib.sha256(str(root).lower().encode("utf-8")).hexdigest()[:8]


def venv_python(venv):
    return venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def package_spec(version):
    override = os.environ.get("SCHOLARFORGE_PACKAGE")
    if override:
        return override
    wheels = sorted((HERE / "wheels").glob("scholarforge-*.whl"))
    if wheels:
        return str(wheels[-1])
    return "scholarforge==" + version


def venv_support():
    import importlib.util

    return importlib.util.find_spec("ensurepip") is not None and importlib.util.find_spec("venv") is not None


LOCK_STALE_SECONDS = 1800
LOCK_WAIT_SECONDS = 900
POLL_SECONDS = 2


def pid_alive(pid):
    """True if a process with this id exists. Never signals it (os.kill would terminate it on Windows)."""
    if pid <= 0:
        return False
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.OpenProcess.restype = wintypes.HANDLE
        kernel32.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
        handle = kernel32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            return ctypes.get_last_error() == 5  # access denied: the process exists
        try:
            code = wintypes.DWORD()
            if not kernel32.GetExitCodeProcess(handle, ctypes.byref(code)):
                return True
            return code.value == 259  # STILL_ACTIVE
        finally:
            kernel32.CloseHandle(handle)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False
    return True


def lock_owners(lock):
    try:
        text = lock.read_text(encoding="ascii", errors="ignore")
    except OSError:
        return []
    return [int(part) for part in text.split() if part.isdigit()]


def write_lock(lock, pids):
    try:
        lock.write_text(" ".join(str(p) for p in pids), encoding="ascii")
    except OSError:
        pass


def acquire_lock(lock, deadline):
    """Exclusive installation lock. The file lists the launcher and its running child (venv/pip), so a
    launcher killed by an impatient MCP client does not block later starts, while a pip process it left
    running still does (two pip runs must never write into the same environment)."""
    while True:
        try:
            fd = os.open(str(lock), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, str(os.getpid()).encode())
            os.close(fd)
            return
        except FileExistsError:
            try:
                age = time.time() - lock.stat().st_mtime
            except FileNotFoundError:
                continue
            owners = lock_owners(lock)
            if age > LOCK_STALE_SECONDS or (owners and not any(pid_alive(p) for p in owners)):
                log("removing a stale installation lock left by process(es) " + (" ".join(map(str, owners)) or "?"))
                try:
                    lock.unlink()
                except FileNotFoundError:
                    pass
                continue
            if time.time() > deadline:
                raise SystemExit("[scholarforge-launcher] another ScholarForge installation is still running "
                                 "(process " + " ".join(map(str, owners)) + "); try again in a few minutes")
            time.sleep(POLL_SECONDS)


def run_locked(cmd, lock):
    # stdin=DEVNULL: on Windows a child that inherits a pipe on which this process (the proxy) has a pending
    # read blocks at start-up until the next MCP message arrives
    proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=sys.stderr)
    write_lock(lock, [os.getpid(), proc.pid])
    code = proc.wait()
    write_lock(lock, [os.getpid()])
    if code:
        raise subprocess.CalledProcessError(code, cmd)


def wheel_fingerprint(spec):
    """sha256 of a bundled wheel, so that a rebuilt wheel with the same version is installed again."""
    path = Path(spec)
    if spec.endswith(".whl") and path.is_file():
        import hashlib

        return hashlib.sha256(path.read_bytes()).hexdigest()
    return None


def ensure_runtime(force=False):
    version = plugin_version()
    root = runtime_root()
    venv = venv_dir(root, version)
    marker = venv / "scholarforge-installed.json"
    spec = package_spec(version)
    fingerprint = wheel_fingerprint(spec)

    def ready():
        try:
            info = json.loads(marker.read_text(encoding="utf-8"))
            return (info.get("spec") == spec and info.get("fingerprint") == fingerprint
                    and Path(info.get("python", "")).exists())
        except (OSError, ValueError):
            return False

    if not force and ready():
        return venv_python(venv)
    root.mkdir(parents=True, exist_ok=True)
    lock = root / ".install.lock"
    acquire_lock(lock, time.time() + LOCK_WAIT_SECONDS)
    try:
        if not force and ready():  # another launcher finished while we waited
            return venv_python(venv)
        had_install = marker.exists()
        if venv.parent != root:
            log("the plugin's data folder is too deep for Windows' 260-character path limit, so the Python "
                "libraries go to a shorter folder")
        log("preparing the ScholarForge runtime in " + str(venv) + " (one-time, a few minutes)")
        if not venv_python(venv).exists() and not venv_support():
            raise SystemExit("[scholarforge-launcher] this Python cannot create virtual environments (the "
                             "'ensurepip' module is missing). Start the plugin through runtime/scholarforge, which "
                             "brings its own Python, or on Debian/Ubuntu: sudo apt install python3-venv.")
        if not venv_python(venv).exists():
            log("creating the private Python environment")
            run_locked([sys.executable, "-m", "venv", str(venv)], lock)
        py = str(venv_python(venv))
        log("updating pip")
        run_locked([py, "-m", "pip", "install", "--disable-pip-version-check", "-q", "--upgrade", "pip"], lock)
        log("installing ScholarForge and its libraries (NumPy, SciPy, SymPy, Matplotlib and others; "
            "about 300 MB, first start only)")
        cmd = [py, "-m", "pip", "install", "--disable-pip-version-check", "-q", spec]
        constraints = HERE / "constraints.txt"
        if constraints.exists() and not os.environ.get("SCHOLARFORGE_PACKAGE"):
            cmd += ["-c", str(constraints)]
        run_locked(cmd, lock)
        if force or (had_install and fingerprint):
            # pip skips a package whose version is already installed; a rebuilt wheel with the same
            # version (or an explicit --reinstall) must still replace the code
            run_locked([py, "-m", "pip", "install", "--disable-pip-version-check", "-q",
                        "--force-reinstall", "--no-deps", spec], lock)
        marker.write_text(json.dumps({"spec": spec, "fingerprint": fingerprint, "python": py,
                                      "installed_at": time.time(), "plugin_version": version}),
                          encoding="utf-8")
        log("runtime ready")
        return venv_python(venv)
    finally:
        try:
            lock.unlink()
        except OSError:
            pass


def version_of(name):
    """(1, 0, 2) for "1.0.2", "venv-1.0.2-py313" and "old-1.0.2-py313"; None for every other name."""
    found = re.fullmatch(r"(?:venv-|old-)?(\d+(?:\.\d+)+)(?:-py\d+)?", name)
    return tuple(int(part) for part in found.group(1).split(".")) if found else None


def in_use(venv):
    """True while a program runs from this environment, and also when that cannot be found out.

    Windows lets a folder be renamed under a running program, but not the program's own file be opened for writing.
    macOS and Linux refuse neither, so there the command lines of all processes are searched. A framework Python on
    macOS (SCHOLARFORGE_PYTHON; the private one is not) puts its own path there, and nothing can be found out.
    """
    if os.name == "nt":
        for name in ("python.exe", "pythonw.exe"):  # every command of the environment runs through one of them
            try:
                with open(venv / "Scripts" / name, "r+b"):
                    pass
            except FileNotFoundError:
                pass
            except OSError:
                return True
        return False
    import sysconfig

    if sysconfig.get_config_var("PYTHONFRAMEWORK"):
        return True
    try:
        ps = subprocess.run(["ps", "-A", "-ww", "-o", "args="], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return True
    return ps.returncode != 0 or ("/%s/%s/bin/" % (venv.parent.name, venv.name)).encode("utf-8") in ps.stdout


def remove_old_environments():
    """Delete the environments of earlier plugin versions (about 450 MB each) and return their names.

    The proxy calls this some time after this version's server has started, so a failed update never costs the
    working installation. An environment that another session still runs from stays until a later start. Each folder
    is first renamed, which takes no time: whatever interrupts the deletion, no half-deleted environment is ever
    started, and the rest goes at the next start. The new name is shorter, so no path outgrows Windows' limit.
    """
    root, current = runtime_root(), version_of(plugin_version())
    lock = root / ".install.lock"
    places = [root, short_root(root)] if os.name == "nt" else [root]
    removed = []
    try:
        acquire_lock(lock, 0)
    except (OSError, SystemExit):
        return removed  # something is being installed: not now
    try:
        for venv in [path for place in places for path in sorted(place.glob("venv-*"))]:
            version = version_of(venv.name)
            if (version is None or current is None or version >= current or venv.is_symlink()
                    or not (venv / "pyvenv.cfg").is_file() or in_use(venv)):
                continue
            old = venv.with_name("old-" + venv.name[len("venv-"):])
            shutil.rmtree(old, ignore_errors=True)
            try:
                venv.rename(old)
            except OSError:
                continue
            removed.append(venv.name)
    finally:
        try:
            lock.unlink()
        except OSError:
            pass
    for place in places:
        for old in place.glob("old-*"):
            if version_of(old.name) and not old.is_symlink():
                shutil.rmtree(old, ignore_errors=True)
    if places[1:]:
        try:
            places[1].rmdir()  # only when nothing is left in it
        except OSError:
            pass
    if removed:
        log("removed the libraries of earlier versions: " + ", ".join(removed))
    return removed


def main(argv):
    if sys.version_info < MIN_PYTHON:
        log("Python %d.%d+ is required (found %s). The plugin brings its own Python when it is started through "
            "runtime/scholarforge (scholarforge.cmd on Windows)." % (MIN_PYTHON[0], MIN_PYTHON[1],
                                                                     sys.version.split()[0]))
        return 1
    if "--where" in argv:
        print(str(runtime_root()))
        return 0
    try:
        py = ensure_runtime(force="--reinstall" in argv)
    except subprocess.CalledProcessError as exc:
        hint = ""
        if package_spec(plugin_version()).startswith("scholarforge=="):
            hint = (" This copy of the plugin has no bundled wheel, so ScholarForge was requested from PyPI;"
                    " if that version is not published there, install a plugin build made with"
                    " 'scripts/build_plugins.py --wheel'.")
        venv = venv_dir(runtime_root(), plugin_version())
        if hits_path_limit(venv):
            hint += (" The folder " + str(venv) + " may be too deep for Windows' 260-character path limit, and long"
                     " paths are turned off in Windows (turning them on needs an administrator).")
        log("installation failed (exit code %s). Check your internet connection and run "
            "'python launcher.py --setup' in a terminal to see the full output." % exc.returncode + hint)
        return 1
    if "--setup" in argv or "--reinstall" in argv:
        out = subprocess.run([str(py), "-m", "scholarforge", "--json", "doctor"], stdin=subprocess.DEVNULL,
                             stdout=subprocess.PIPE,
                             stderr=sys.stderr)
        try:
            report = json.loads(out.stdout.decode("utf-8").strip().splitlines()[-1])
            missing = [c["name"] for c in report.get("checks", []) if not c["ok"]]
            log("ScholarForge runtime OK; missing or optional components: " + (", ".join(missing) or "none"))
        except (ValueError, IndexError, KeyError):
            log("runtime installed, but diagnostics did not run cleanly")
        return 0
    env = dict(os.environ)
    env.setdefault("PYTHONIOENCODING", "utf-8")
    if os.name != "nt":
        os.execve(str(py), [str(py), "-m", "scholarforge.mcp.server"], env)
    proc = subprocess.run([str(py), "-m", "scholarforge.mcp.server"], env=env)
    return proc.returncode


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
