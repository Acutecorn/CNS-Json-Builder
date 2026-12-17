# CNS JSON Builder for Unreal Editor 4.26.2

An unofficial Unreal Editor tool for Stellar Blade modders. Right-click your mod folder, fill in a clear form, and
save the `.dekcns.json` file for the [Custom Nanosuit System](https://www.nexusmods.com/stellarblade/mods/1496) (CNS).

The tool reads your mod folder (models, materials, textures, shape keys), fills in what it can, and warns you about
common mistakes before you save.

![CNS JSON Builder preview](Previews/1.png)
![CNS JSON Builder preview](Previews/2.png)
![CNS JSON Builder preview](Previews/3.png)

## Contents

- [Features](#features)
- [Requirements](#requirements)
- [Install from a release (no compiling)](#install-from-a-release-no-compiling)
- [Build it yourself](#build-it-yourself)
- [How to use it](#how-to-use-it)
  - [If the editor does not list every material parameter](#if-the-editor-does-not-list-every-material-parameter)
  - [Opening an existing file](#opening-an-existing-file)
  - [What is remembered](#what-is-remembered)
- [The Refresh button, the Save folder and your privacy](#the-refresh-button-the-save-folder-and-your-privacy)
- [Optional: app-style window](#optional-app-style-window)
- [If something does not work](#if-something-does-not-work)
- [Project layout](#project-layout)
- [Credits](#credits)

## Features

- **Right-click the mod folder** in the Content Browser and choose **Build CNS JSON** (needs the small `CNSFolderMenu`
  plugin). Without it you can still right-click any asset in the folder.
- **Reads your folder:** skeletal meshes, material slots, the materials' scalar, vector and texture parameters,
  textures, physics assets, animation blueprints and shape keys (morph targets).
- **Step-by-step form:** Outfit details, Models, Shape keys, Materials, Textures, Player options. Every field has a
  `?` help icon, and the CNS JSON key it writes is shown in brackets, e.g. *Setting (ParamName)*.
- **Tick lists instead of typing:** tick the shape keys and material settings players should get and the matching
  controls are created, filled with the material's current values.
- **Colour pickers and drag-to-change numbers** for vector controls (RGBA).
- **Textures section:** texture choices with a click-to-open list of the textures in your folder, and you can still
  type any path.
- **Player options list:** grouped (body sliders, show/hide switches, number sliders, colour pickers), collapsible,
  searchable.
- **Warnings before you save:** meshes with no material assigned, empty fields, broken *ControlledBy* links,
  models that are not in the scanned folder, and more.
- **Live JSON preview** (resizable, can be hidden) so you can see exactly what will be written.
- **Refresh from Unreal** after you add or change assets, without losing what you typed.
- **Drag and drop a `.dekcns.json` opens as the form (files with trailing commas or comments are accepted).
- **Save to a folder you choose** (with a Windows folder dialog), under any file name.
- Opens in your **default browser**. It never installs, picks or forces a browser.

## Requirements

- Unreal Engine **4.26.2** (Epic Games Launcher build) or a compatible engine.
- In the Unreal project: the **Python Editor Script Plugin** and **Editor Scripting Utilities** plugins.
  `CNSJsonBuilder` enables them for you; if the menu entry is missing, check Edit > Plugins.
- Windows. (The Browse button uses the Windows folder dialog; everything else is just Python and a browser.)

## Install from a release (no compiling)

1. Close Unreal.
2. Download the zip from this repository's **Releases** page and extract it.
3. Copy both `CNSJsonBuilder` and `CNSFolderMenu` into `<YourProject>/Plugins/` (create `Plugins` if needed).
4. Open the project, right-click your mod folder and choose **Build CNS JSON**.

The release contains one compiled, unsigned DLL (`CNSFolderMenu`). It only adds the folder menu entry and passes the
folder to the Python tool. Its source is in this repository, so you can build it yourself instead (below).

## Build it yourself

Needed for custom or source-built engines, or if you prefer not to run a downloaded DLL.

1. Install Visual Studio 2019 with **Game development with C++**.
2. Download this repository (**Code > Download ZIP**) and extract it.
3. Run `BuildFolderMenu.bat`. It looks for UE 4.26 in the registry and asks if it cannot find it. 
4. Copy `CNSJsonBuilder` and `Built/CNSFolderMenu` into `<YourProject>/Plugins/`.
   Do **not** copy the uncompiled `CNSFolderMenu` folder: Unreal would report missing modules.

   If you prefer not to run the batch file, run the equivalent command in PowerShell:

```powershell
& "YOUR-UE-PATH\UE_4.26\Engine\Build\BatchFiles\RunUAT.bat" BuildPlugin `
  -Plugin="YOUR-EXTRACTION-PATH\CNS-JSON-Builder\CNSFolderMenu\CNSFolderMenu.uplugin" `
  -Package="YOUR-EXTRACTION-PATH\CNS-JSON-Builder\Built\CNSFolderMenu" `
  -TargetPlatforms=Win64 `
  -Rocket
```

  Replace `YOUR-UE-PATH` with where Unreal is installed (for example `C:\Program Files\Epic Games`) and `YOUR-EXTRACTION-PATH` with the folder you extracted this repository to (for example `C:\Mods`).

   `-Rocket` is for an Epic Launcher or installed engine. For a regular source-built engine, remove `-Rocket`; the
   batch file includes this flag, so edit it out there if you use the batch file with a source build.
   
   When it finishes, close Unreal if it is open, then copy these two folders into `<YourProject>/Plugins/`:

- `CNSJsonBuilder`, from the repository folder you extracted
- `CNSFolderMenu`, from inside `Built`

Do not copy the `CNSFolderMenu` folder that sits next to `CNSJsonBuilder` in the repository: that one is uncompiled source, and Unreal will report missing modules.
   
`CNSJsonBuilder` works on its own, without the DLL: right-click any asset inside your mod folder and choose
**Build CNS JSON for this folder**.

## How to use it

Right-click your mod folder (for example `/Game/OutfitMods/MyMod`). The form opens in your browser.

1. **Outfit details:** outfit ID, display name, description, character, requirement, outfit part and menu icon
   (a dropdown of the images in your folder).
2. **Models:** the first mesh found is added. Use **+ Add additional model** for others. Tick *Advanced* to override
   materials per model (writes `OutfitDatas`).
3. **Shape keys:** tick the body sliders players should get. Edit the name players see, and the range.
4. **Materials:** for each material slot, tick the number (scalar) and colour (vector) settings players can change.
5. **Textures:** add texture choices, each with a description and a texture, and pick which one is selected at start.
6. **Player options:** every control players will see in the CNS menu. Open a row to rename it, change its description
   or set where it starts. Rarely used fields (association, layer index, *ControlledBy*) are under **Advanced**.

Then check **Check before saving**, type a **File name**, optionally choose a **Save folder** (for example the game's
`~mods/CustomNanosuitSystem/Cosmetics/` folder), and press **Save .dekcns.json**. With the folder box empty, or if Unreal
cannot be reached, the file goes to the browser's normal download folder.

### If the editor does not list every material parameter

Unreal's scripting does not always report every parameter, especially for layered materials. Export the material from
FModel as `.json` and **drop it onto the page** (or onto that material's box). All its parameters then appear in the
lists. They are remembered, and survive **Refresh**.

### Opening an existing file

Use **Open existing JSON** or drop a `.dekcns.json` onto the page. Fields the form does not know about are dropped and
missing optional fields are filled in with defaults, so keep a copy of hand-edited files. Saved files are always clean,
strict JSON.

### What is remembered

Within one launch, the form is remembered if you reload the page. A new launch from Unreal starts from the folder scan,
so a file you opened last time does not come back. Your own work on a folder is remembered between launches.
Save before launching again. **Start over** rebuilds the form from the scan.

## The Refresh button, the Save folder and your privacy

To make **Refresh**, **Save to folder** and **Browse** work, the Python plugin starts a small web server inside Unreal.
It listens **only on your own PC** (`127.0.0.1`, never the network), answers only to a random secret key that is
embedded in the page for that launch, and stops when Unreal closes. It only can:

- rescan the folder you right-clicked,
- write a file named `<name>.dekcns.json` into the folder you chose,
- open the Windows folder dialog.

The tool has no internet access, collects nothing and phones nowhere. The page's `localStorage` (your last form) stays in
your browser. If Unreal is restarted, right-click the folder again.

## Optional: app-style window

If you would rather have a window without tabs or an address bar, create `Saved/CNSJsonBuilder/settings.json` in your
project with `{"openIn": "app"}`. It then uses Microsoft Edge or Google Chrome if one is installed, and falls back to your
default browser if not. This is off by default.

## If something does not work

Open Window > Developer Tools > Output Log and look for `CNS Builder` or Python errors.

- **No menu entry:** check **Python Editor Script Plugin** and **Editor Scripting Utilities** are enabled (Edit > Plugins).
  If you only copied `CNSJsonBuilder`, right-click an asset instead of the folder.
- **Unreal reports missing modules / could not compile:** you copied the uncompiled `CNSFolderMenu`. Copy
  `Built/CNSFolderMenu` instead, or the release version.
- **No shape keys listed:** your engine build does not expose them to Python. The tool falls back to reading the mesh
  by exporting it; if that also fails, type the names in by hand.
- **A material shows few parameters:** drop its FModel `.json` onto the page (see above).
- **Refresh or Save says it cannot reach Unreal:** the editor was restarted or closed. Right-click the folder again.

## Project layout

```
CNSJsonBuilder/                 Python tool (a content-only plugin)
  Content/Python/init_unreal.py   registers the asset right-click entry at editor start
  Content/Python/cns_builder/
    __init__.py                   folder scan, local server, opens the page
    builder.html                  the whole form: one file, no libraries, no internet requests (it only talks to the local server)
CNSFolderMenu/                  tiny C++ editor plugin: adds "Build CNS JSON" to the folder right-click menu
BuildFolderMenu.bat             compiles CNSFolderMenu for your engine
```

## Credits

- [Custom Nanosuit System](https://www.nexusmods.com/stellarblade/mods/1496) and its
  [JSON documentation](https://github.com/Dekita/SB-CustomNanosuitSystem-Docs) by Dekita. This tool only writes the file format
  that CNS defines.
- The approach of running Python tools from Unreal's right-click menu was guided by
  [Json2DA](https://github.com/peek6/Json2DA) by peek6, based on [Tangerie's Json2DA](https://github.com/Tangerie/Json2DA).
  No code from Json2DA is included here.
- [FModel](https://fmodel.app/) is the tool whose material `.json` exports the form can read. It is not included.

