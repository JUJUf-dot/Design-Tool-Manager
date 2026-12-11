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
- Removing an item moves its manager-library copy and installed manager copy into `data/quarantine`; it does not permanently delete them.
- Installation copies plugins only into a `DesignToolManager` subfolder under the configured host plugin directory.
- Disable/remove refuses to delete a recorded installation path outside that dedicated folder.
- AutoCAD autoload covers `.lsp`, `.fas`, and `.vlx`. SketchUp uses a manager-owned top-level Ruby loader.

## Notes

Select **＋新增工具** and choose AutoCAD or SketchUp explicitly for ambiguous file types. CAD `.lsp/.fas/.vlx` and SketchUp `.rb` files are validated against their category. `data/settings.json` and `data/plugins.json` are editable JSON files stored beside the EXE.


## 修正版補充（清單選取與安全移除）

- 清單新增「更新清單」按鈕，可重新核對管理器安裝副本是否仍存在。
- Treeview 同時使用選取事件與滑鼠列點擊事件，避免 Windows ttk 主題下選取事件未更新右側說明。
- 清單列以工具資料索引作為識別值，點選時會再次核對所屬軟體分類。
- 「停用」與「從清單移除」不再永久刪除管理器管理的檔案；檔案會移至 `data/quarantine` 隔離區。
- 移除前會驗證來源路徑必須位於管理器 `plugins` 或專用安裝目錄內；不符合就拒絕操作。
- 移除途中若發生錯誤，程式會嘗試把已移動的檔案還原。
- 使用者原始來源檔不會被刪除。隔離區檔案可由使用者手動移回原路徑復原。

注意：此版本仍以管理器專用子目錄作為安裝範圍；既有 AutoCAD / SketchUp loader 檔案不會在移除單一工具時自動刪除，以免影響其他外掛。


## Regression tests

Run the path-safety tests from the project root:

```powershell
py -3 -m unittest discover -s tests -v
```

The tests cover in-root paths, outside paths, directories, symbolic links, and missing managed targets. The UI is still a Windows Tk application; verify row selection and quarantine restore on Windows after downloading the latest build.

## Quarantine and restore

- **停用／移除安裝** moves only the single installed file directly inside the configured `DesignToolManager` install folder.
- **從清單移除** moves the manager-library copy and, when present, the installed copy into `data/quarantine`.
- Every quarantined file is indexed in `data/quarantine_index.json` with its original path and tool category.
- Use **隔離區還原** in the application to restore a selected file. The restore action refuses to overwrite an existing file and only allows restoration into the manager's library or the manager-owned install folder.
- Symbolic links, directories, and paths outside those managed roots are rejected. Original source files selected when adding a tool are not touched.
