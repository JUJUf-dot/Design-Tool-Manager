# Design Tool Manager

Windows desktop manager for AutoCAD and SketchUp plugins. The interface shows separate searchable lists and keeps tool notes, version, status, and actions.

## Build on GitHub

1. Create or open a GitHub repository and place these project files at its root.
2. Push to `main`/`master`, or choose **Actions → Build Windows app → Run workflow**.
3. Download the `DesignToolManager-Windows` artifact from the completed run.
4. Extract the ZIP and run `DesignToolManager.exe`. Keep the adjacent `data` and `plugins` folders together with the executable.

The workflow builds the Windows EXE on GitHub's Windows runner. This local environment can validate Python syntax and safety helpers, but cannot produce or validate the Windows EXE.

## Safety behavior

- Adding an item copies the selected source into `plugins/`; the original source is never deleted.
- Removing an item deletes its database record and manager copy only.
- Installation copies plugins only into a `DesignToolManager` subfolder under the configured host plugin directory.
- Disable/remove refuses to delete a recorded installation path outside that dedicated folder.
- AutoCAD autoload covers `.lsp`, `.fas`, and `.vlx`. SketchUp uses a manager-owned top-level Ruby loader.

## Notes

Select **＋新增工具** and choose AutoCAD or SketchUp explicitly for ambiguous file types. CAD `.lsp/.fas/.vlx` and SketchUp `.rb` files are validated against their category. `data/settings.json` and `data/plugins.json` are editable JSON files stored beside the EXE.
