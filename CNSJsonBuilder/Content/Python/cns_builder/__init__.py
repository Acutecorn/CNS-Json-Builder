"""CNS JSON Builder: scan a mod folder in Unreal 4.26 and open the JSON form."""
import io
import json
import os
import pathlib
import re
import subprocess
import tempfile
import threading
import uuid
try:
    import queue
except ImportError:
    import Queue as queue
from http.server import BaseHTTPRequestHandler, HTTPServer
from socketserver import ThreadingMixIn
from urllib.parse import urlparse, parse_qs
import webbrowser

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))


def register_menus():
    """Adds the entry to the asset right-click menu (needs no compiled code)."""
    menus = unreal.ToolMenus.get()
    menu = menus.extend_menu("ContentBrowser.AssetContextMenu")
    entry = unreal.ToolMenuEntry(name="CNSBuildJson", type=unreal.MultiBlockType.MENU_ENTRY)
    entry.set_label("Build CNS JSON for this folder")
    entry.set_tool_tip("Scan the folder holding this asset and open the CNS JSON builder")
    entry.set_string_command(
        type=unreal.ToolMenuStringCommandType.PYTHON,
        custom_type="",
        string="import cns_builder; cns_builder.build_from_selection()",
    )
    menu.add_menu_entry("GetAssetActions", entry)
    menus.refresh_all_widgets()


def build_from_selection():
    assets = unreal.EditorUtilityLibrary.get_selected_assets()
    if not assets:
        unreal.log_warning("CNS Builder: select an asset inside your mod folder first.")
        return
    package = assets[0].get_path_name().split(".")[0]
    folder = package.rsplit("/", 1)[0]
    # /Game/OutfitMods/<ModName>/Textures/... -> /Game/OutfitMods/<ModName>
    match = re.match(r"^(/Game/OutfitMods/[^/]+)", folder)
    build([match.group(1) if match else folder])


def build(folders):
    """Entry point. folders is a list of content paths such as /Game/OutfitMods/MyMod."""
    folders = [_clean_folder(f) for f in folders]
    data = scan(folders)
    data["refresh"] = _register_refresh(folders)
    out_dir = _out_dir()
    data["saveDir"] = _settings().get("saveDir", "")
    out_file = os.path.join(out_dir, data["modName"] + ".html")
    with io.open(os.path.join(HERE, "builder.html"), "r", encoding="utf-8") as fp:
        page = fp.read()
    payload = json.dumps(data).replace("<", "\\u003c")
    with io.open(out_file, "w", encoding="utf-8") as fp:
        fp.write(page.replace("/*__SCAN__*/null", payload))
    _open_page(out_file)
    unreal.log("CNS Builder: opened " + out_file)


# ---------------------------------------------------------------------------
# Refresh support. The form's Refresh button asks this tiny server, which only
# listens on 127.0.0.1 (your own PC), to rescan the folder. The scan itself runs
# on Unreal's main thread, because the editor API is not safe to call elsewhere.
# ---------------------------------------------------------------------------
_tokens = {}          # secret token -> list of folders
_jobs = queue.Queue()
_server = None
_tick_handle = None


class _Server(ThreadingMixIn, HTTPServer):
    daemon_threads = True


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        url = urlparse(self.path)
        token = parse_qs(url.query).get("token", [""])[0]
        if token not in _tokens or url.path not in ("/scan", "/browse"):
            return self._send(403, {"error": "forbidden"})
        if url.path == "/browse":
            try:
                start = parse_qs(url.query).get("start", [""])[0]
                return self._send(200, {"path": _pick_folder(start)})
            except Exception as error:
                return self._send(500, {"error": str(error)})
        job = {"folders": _tokens[token], "done": threading.Event(), "result": None}
        _jobs.put(job)
        if not job["done"].wait(60):
            return self._send(504, {"error": "Unreal did not answer in time"})
        self._send(200, job["result"])

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_POST(self):
        url = urlparse(self.path)
        token = parse_qs(url.query).get("token", [""])[0]
        if url.path != "/save" or token not in _tokens:
            return self._send(403, {"error": "forbidden"})
        try:
            size = int(self.headers.get("Content-Length", 0))
            if size > 5 * 1024 * 1024:
                raise ValueError("File too large.")
            request = json.loads(self.rfile.read(size).decode("utf-8"))
            self._send(200, {"path": _save_file(request)})
        except Exception as error:
            self._send(400, {"error": str(error)})

    def _send(self, code, body):
        raw = json.dumps(body).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


def _pump(delta_time=0.0):
    """Runs on Unreal's main thread every editor tick."""
    while True:
        try:
            job = _jobs.get_nowait()
        except queue.Empty:
            return
        try:
            job["result"] = scan(job["folders"])
        except Exception as error:
            job["result"] = {"error": str(error)}
        job["done"].set()


def _register_refresh(folders):
    global _server, _tick_handle
    try:
        if _server is None:
            _server = _Server(("127.0.0.1", 0), _Handler)
            threading.Thread(target=_server.serve_forever, daemon=True).start()
        if _tick_handle is None:
            _tick_handle = unreal.register_slate_post_tick_callback(_pump)
        token = uuid.uuid4().hex
        _tokens[token] = list(folders)
        return {"port": _server.server_address[1], "token": token}
    except Exception as error:
        unreal.log_warning("CNS Builder: Refresh button unavailable: " + str(error))
        return None


def _open_page(path):
    """Opens the form in the user's default browser. Only if the user opts in with
    {"openIn": "app"} in settings.json is it opened as an app-style window in Edge or Chrome."""
    url = pathlib.Path(path).resolve().as_uri()
    if _settings().get("openIn") == "app":
        roots = [os.environ.get(name) for name in ("ProgramFiles(x86)", "ProgramFiles", "LocalAppData")]
        for root in filter(None, roots):
            for relative in (r"Microsoft\Edge\Application\msedge.exe", r"Google\Chrome\Application\chrome.exe"):
                exe = os.path.join(root, relative)
                if os.path.isfile(exe):
                    try:
                        subprocess.Popen([exe, "--app=" + url, "--window-size=1500,950"])
                        return
                    except Exception as error:
                        unreal.log_warning("CNS Builder: could not open app window: " + str(error))
    webbrowser.open(url)


_pick_lock = threading.Lock()


def _pick_folder(start):
    """Shows the normal Windows folder dialog. Returns the chosen path, or '' if cancelled."""
    if os.name != "nt":
        raise RuntimeError("The folder dialog is only available on Windows. Type the path instead.")
    with _pick_lock:
        try:
            return _pick_folder_shell(start)
        except Exception as error:
            unreal.log_warning("CNS Builder: native folder dialog failed (" + str(error) + "), trying PowerShell")
            return _pick_folder_powershell(start)


def _pick_folder_shell(start):
    import ctypes
    from ctypes import wintypes
    shell32, ole32, user32 = ctypes.windll.shell32, ctypes.windll.ole32, ctypes.windll.user32
    callback_type = ctypes.WINFUNCTYPE(ctypes.c_int, wintypes.HWND, wintypes.UINT, wintypes.LPARAM, wintypes.LPARAM)

    class BROWSEINFO(ctypes.Structure):
        _fields_ = [("hwndOwner", wintypes.HWND), ("pidlRoot", ctypes.c_void_p),
                    ("pszDisplayName", ctypes.c_void_p), ("lpszTitle", ctypes.c_wchar_p),
                    ("ulFlags", wintypes.UINT), ("lpfn", callback_type),
                    ("lParam", wintypes.LPARAM), ("iImage", ctypes.c_int)]

    shell32.SHBrowseForFolderW.argtypes = [ctypes.POINTER(BROWSEINFO)]
    shell32.SHBrowseForFolderW.restype = ctypes.c_void_p
    shell32.SHGetPathFromIDListW.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    ole32.CoTaskMemFree.argtypes = [ctypes.c_void_p]
    user32.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    user32.SendMessageW.restype = wintypes.LPARAM

    initial = ctypes.create_unicode_buffer(start if start and os.path.isdir(start) else "")

    def on_event(hwnd, message, lparam, data):
        if message == 1:  # BFFM_INITIALIZED: bring to front and preselect the current folder
            user32.SetForegroundWindow(hwnd)
            if initial.value:
                user32.SendMessageW(hwnd, 0x467, 1, ctypes.addressof(initial))
        return 0

    callback = callback_type(on_event)  # keep a reference while the dialog is open
    name = ctypes.create_unicode_buffer(260)
    info = BROWSEINFO(None, None, ctypes.addressof(name), "Choose the folder to save the .dekcns.json into",
                      0x1 | 0x40, callback, 0, 0)  # only folders, new-style dialog
    ole32.CoInitializeEx(None, 2)
    try:
        pidl = shell32.SHBrowseForFolderW(ctypes.byref(info))
        if not pidl:
            return ""
        path = ctypes.create_unicode_buffer(1024)
        shell32.SHGetPathFromIDListW(pidl, ctypes.addressof(path))
        ole32.CoTaskMemFree(pidl)
        return path.value
    finally:
        ole32.CoUninitialize()


def _pick_folder_powershell(start):
    script = ("Add-Type -AssemblyName System.Windows.Forms; "
              "$d = New-Object System.Windows.Forms.FolderBrowserDialog; $d.SelectedPath = $env:CNS_START; "
              "$o = New-Object System.Windows.Forms.Form; $o.TopMost = $true; "
              "if ($d.ShowDialog($o) -eq 'OK') { [Console]::Out.Write($d.SelectedPath) }")
    env = dict(os.environ, CNS_START=start if start and os.path.isdir(start) else "")
    output = subprocess.check_output(["powershell", "-NoProfile", "-STA", "-Command", script],
                                     env=env, creationflags=0x08000000)  # no console window
    return output.decode("utf-8", "replace").strip()


def _out_dir():
    folder = os.path.join(
        unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()),
        "CNSJsonBuilder",
    )
    if not os.path.isdir(folder):
        os.makedirs(folder)
    return folder


def _settings():
    """Remembered options, stored next to the generated pages so they do not depend on the browser."""
    try:
        with io.open(os.path.join(_out_dir(), "settings.json"), "r", encoding="utf-8") as fp:
            return json.load(fp)
    except Exception:
        return {}


def _save_settings(values):
    settings = _settings()
    settings.update(values)
    with io.open(os.path.join(_out_dir(), "settings.json"), "w", encoding="utf-8") as fp:
        json.dump(settings, fp, indent=2)


_NAME = re.compile(r"^[\w\- ]+\.dekcns\.json$")


def _save_file(request):
    """Writes the JSON the form sends into the folder the user chose."""
    name = str(request.get("name", ""))
    folder = str(request.get("dir", "")).strip().strip('"').strip("'")
    content = request.get("content")
    if not _NAME.match(name):
        raise ValueError("Invalid file name.")
    if not folder or not os.path.isabs(folder):
        raise ValueError("Type the full path of the folder, for example D:\\Mods\\Cosmetics")
    if not isinstance(content, str):
        raise ValueError("Nothing to save.")
    if not os.path.isdir(folder):
        os.makedirs(folder)
    target = os.path.join(folder, name)
    with io.open(target, "w", encoding="utf-8", newline="\n") as fp:
        fp.write(content)
    _save_settings({"saveDir": folder})
    unreal.log("CNS Builder: saved " + target)
    return target


def _clean_folder(folder):
    folder = folder.rstrip("/")
    return folder[4:] if folder.startswith("/All/") else folder


def _attempt(function, default):
    """Some properties are not exposed in every engine build; skip those."""
    try:
        return function()
    except Exception as error:
        unreal.log_warning("CNS Builder: " + str(error))
        return default


def scan(folders):
    data = {
        "modName": folders[0].rsplit("/", 1)[-1],
        "folders": folders,
        "meshes": [],
        "materials": {},
        "textures": [],
        "physics": [],
        "animBPs": [],
    }
    library = unreal.EditorAssetLibrary
    for folder in folders:
        for path in library.list_assets(folder, recursive=True, include_folder=False):
            asset_data = library.find_asset_data(path)
            kind = str(asset_data.asset_class)
            path = str(asset_data.object_path)
            if kind == "SkeletalMesh":
                unreal.log("CNS Builder: found mesh " + path)
            if kind == "SkeletalMesh":
                data["meshes"].append(_attempt(lambda: _mesh(path, data), _empty_mesh(path)))
            elif kind in ("Material", "MaterialInstanceConstant"):
                _add_material(path, data)
            elif kind == "Texture2D":
                data["textures"].append(path)
            elif kind == "PhysicsAsset":
                data["physics"].append(path)
            elif kind == "AnimBlueprint":
                data["animBPs"].append(path)
    return data


def _empty_mesh(path):
    return {"path": path, "slots": [], "morphs": []}


def _mesh(path, data):
    mesh = unreal.load_asset(path)
    result = _empty_mesh(path)
    for slot in _attempt(lambda: list(mesh.get_editor_property("materials")), []):
        material = slot.get_editor_property("material_interface")
        material_path = material.get_path_name() if material else ""
        result["slots"].append({
            "name": str(slot.get_editor_property("material_slot_name")),
            "material": material_path,
        })
        if material_path:
            _add_material(material_path, data)
    result["morphs"] = _morph_names(mesh)
    unreal.log("CNS Builder: {} - {} material slot(s), {} shape key(s)".format(
        path, len(result["slots"]), len(result["morphs"])))
    return result


def _morph_names(mesh):
    for getter in (
        lambda: mesh.get_all_morph_target_names(),
        lambda: [m.get_name() for m in mesh.get_editor_property("morph_targets")],
    ):
        try:
            return [str(name) for name in getter()]
        except Exception:
            pass
    return _attempt(lambda: _morphs_from_fbx(mesh), [])


def _morphs_from_fbx(mesh):
    """Fallback: export a temporary ASCII FBX and read its blend shape channel names."""
    handle, filename = tempfile.mkstemp(suffix=".fbx")
    os.close(handle)
    try:
        options = unreal.FbxExportOption()
        options.set_editor_property("ascii", True)
        options.set_editor_property("export_morph_targets", True)
        options.set_editor_property("level_of_detail", False)
        task = unreal.AssetExportTask()
        for key, value in (("object", mesh), ("filename", filename), ("options", options),
                           ("exporter", unreal.SkeletalMeshExporterFBX()), ("automated", True),
                           ("prompt", False), ("replace_identical", True)):
            task.set_editor_property(key, value)
        if not unreal.Exporter.run_asset_export_task(task):
            return []
        with io.open(filename, "r", encoding="utf-8", errors="replace") as fp:
            names = re.findall(r'"SubDeformer::([^"]+)",\s*"BlendShapeChannel"', fp.read())
        return list(dict.fromkeys(names))
    finally:
        os.remove(filename)


def _add_material(path, data):
    if path in data["materials"]:
        return
    data["materials"][path] = []
    data["materials"][path] = _attempt(lambda: _parameters(unreal.load_asset(path)), [])


def _parameters(material):
    found = {}
    overridden = set()

    def add(kind, name, association, layer, value):
        key = (kind, name, association, layer)
        if key not in found:
            found[key] = {"type": kind, "name": name, "association": association,
                          "layer": layer, "value": value}

    # Instance overrides carry the layer and association, so read them first,
    # walking up the parent chain.
    node = material
    while node is not None and isinstance(node, unreal.MaterialInstanceConstant):
        for kind, prop in (("Scalar", "scalar_parameter_values"),
                           ("Vector", "vector_parameter_values"),
                           ("Texture", "texture_parameter_values")):
            for item in _attempt(lambda: list(node.get_editor_property(prop)), []):
                info = item.get_editor_property("parameter_info")
                name = str(info.get_editor_property("name"))
                association = _association(info.get_editor_property("association"))
                layer = -1 if association == "Global" else int(info.get_editor_property("index"))
                value = _value(kind, item.get_editor_property("parameter_value"))
                add(kind, name, association, layer, value)
                overridden.add((kind, name))
        node = node.get_editor_property("parent")

    # Then any remaining parameters the editor knows about.
    editing = unreal.MaterialEditingLibrary
    for kind, getter in (("Scalar", "get_scalar_parameter_names"),
                         ("Vector", "get_vector_parameter_names"),
                         ("Texture", "get_texture_parameter_names")):
        for name in _attempt(lambda: list(getattr(editing, getter)(material)), []):
            if (kind, str(name)) not in overridden:
                add(kind, str(name), "Global", -1, _current_value(material, kind, name))
    return list(found.values())


def _current_value(material, kind, name):
    prefix = ("get_material_instance_" if isinstance(material, unreal.MaterialInstanceConstant)
              else "get_material_default_")
    try:
        getter = getattr(unreal.MaterialEditingLibrary, prefix + kind.lower() + "_parameter_value")
        return _value(kind, getter(material, name))
    except Exception:
        return None


def _association(value):
    text = str(value).upper()
    if "LAYER_PARAMETER" in text:
        return "Layer"
    if "BLEND_PARAMETER" in text:
        return "Blend"
    return "Global"


def _value(kind, value):
    if kind == "Scalar":
        return round(float(value), 5)
    if kind == "Vector":
        return [round(float(c), 5) for c in (value.r, value.g, value.b, value.a)]
    return value.get_path_name() if value else ""
