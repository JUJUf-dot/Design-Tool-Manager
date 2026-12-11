# -*- coding: utf-8 -*-
"""Design Tool Manager v2.1 - CAD / SketchUp plugin list manager."""
import os
import sys
import json
import shutil
import time
import subprocess
import tkinter as tk
from pathlib import Path
from tkinter import ttk, filedialog, messagebox, simpledialog

HOME = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
DATA, STORE = HOME / "data", HOME / "plugins"
CFG, DB = DATA / "settings.json", DATA / "plugins.json"
BEGIN, END = "; >>> DESIGN TOOL MANAGER AUTOLOAD >>>", "; <<< DESIGN TOOL MANAGER AUTOLOAD <<<"
CAD_EXTS = {".lsp", ".fas", ".vlx"}
SK_EXTS = {".rb"}
RUN_EXTS = {".exe", ".bat", ".cmd"}


def read_json(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError, TypeError):
        return default


def write_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


def is_within(path, root):
    """Return True only when the resolved path is contained by the resolved root."""
    try:
        Path(path).expanduser().resolve(strict=False).relative_to(
            Path(root).expanduser().resolve(strict=False)
        )
        return True
    except (OSError, RuntimeError, ValueError):
        return False


def validate_managed_file(path, root, *, must_exist=True):
    """Validate a single non-symlink file inside a manager-owned directory."""
    raw = Path(path).expanduser()
    base = Path(root).expanduser().resolve(strict=False)
    if raw.is_symlink():
        raise ValueError("拒絕操作符號連結，避免檔案指向管理目錄之外。")
    resolved = raw.resolve(strict=False)
    if resolved == base or not is_within(resolved, base):
        raise ValueError("檔案不在允許的管理目錄內，已拒絕操作。")
    if must_exist and not resolved.is_file():
        raise FileNotFoundError(resolved)
    if resolved.exists() and not resolved.is_file():
        raise ValueError("只允許操作單一檔案，不允許移動資料夾。")
    return resolved


class ToolManager(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Design Tool Manager｜CAD / SketchUp 工具中心")
        self.geometry("1120x730")
        self.minsize(940, 620)
        DATA.mkdir(exist_ok=True)
        STORE.mkdir(exist_ok=True)
        self.cfg = read_json(CFG, {
            "autocad_support": "",
            "sketchup_plugins": str(Path(os.getenv("APPDATA", "")) / "SketchUp/SketchUp 2021/SketchUp/Plugins"),
            "autocad_exe": "", "sketchup_exe": ""})
        self.tools = read_json(DB, [])
        if not isinstance(self.tools, list):
            self.tools = []
        self.query = tk.StringVar()
        self.selected_index = None
        self.row_to_index = {}
        self.build_ui()
        self.render_lists()

    def build_ui(self):
        try:
            ttk.Style(self).theme_use("vista")
        except tk.TclError:
            pass
        header = tk.Frame(self, padx=18, pady=12)
        header.pack(fill="x")
        tk.Label(header, text="DESIGN TOOL MANAGER", font=("Microsoft JhengHei UI", 19, "bold")).pack(anchor="w")
        tk.Label(header, text="AutoCAD 與 SketchUp 外掛分開管理｜選取列查看說明", fg="#555").pack(anchor="w")
        top = ttk.Frame(self, padding=(16, 5, 16, 8)); top.pack(fill="x")
        ttk.Button(top, text="開啟 AutoCAD", command=lambda: self.launch_app("autocad_exe")).pack(side="left", padx=(0, 6))
        ttk.Button(top, text="開啟 SketchUp", command=lambda: self.launch_app("sketchup_exe")).pack(side="left", padx=6)
        ttk.Button(top, text="＋ 新增工具", command=self.add_tool).pack(side="left", padx=12)
        ttk.Button(top, text="↻ 更新清單", command=self.refresh_lists).pack(side="left", padx=4)
        ttk.Button(top, text="程式路徑設定", command=self.settings_dialog).pack(side="right", padx=4)
        ttk.Button(top, text="建立桌面捷徑", command=self.create_desktop_launcher).pack(side="right", padx=4)
        search = ttk.Frame(self, padding=(16, 0, 16, 8)); search.pack(fill="x")
        ttk.Label(search, text="搜尋：").pack(side="left")
        ent = ttk.Entry(search, textvariable=self.query, width=38); ent.pack(side="left")
        ent.bind("<KeyRelease>", lambda _e: self.render_lists())
        ttk.Label(search, text="  名稱、版本、分類與說明", foreground="#666").pack(side="left", padx=8)

        body = ttk.Frame(self, padding=(16, 2, 16, 12)); body.pack(fill="both", expand=True)
        lists = ttk.Frame(body); lists.pack(side="left", fill="both", expand=True)
        self.trees = {}
        for app, title in (("AutoCAD", "AutoCAD 外掛"), ("SketchUp", "SketchUp 外掛")):
            box = ttk.LabelFrame(lists, text=title, padding=8); box.pack(fill="both", expand=True, pady=(0, 8))
            bar = ttk.Frame(box); bar.pack(fill="x", pady=(0, 5))
            ttk.Button(bar, text=f"＋新增 {('CAD' if app == 'AutoCAD' else 'SketchUp')} 外掛", command=lambda a=app: self.add_tool(a)).pack(side="left")
            tree = ttk.Treeview(box, columns=("name", "version", "status", "actions"), show="headings", height=8, selectmode="browse")
            for col, label, width in (("name", "名稱", 220), ("version", "版本", 75), ("status", "狀態", 100), ("actions", "操作類別", 140)):
                tree.heading(col, text=label); tree.column(col, width=width, anchor="w")
            scroll = ttk.Scrollbar(box, orient="vertical", command=tree.yview); tree.configure(yscrollcommand=scroll.set)
            tree.pack(side="left", fill="both", expand=True); scroll.pack(side="right", fill="y")
            tree.bind("<<TreeviewSelect>>", lambda _e, a=app: self.on_tree_select(a))
            # Handle the row directly as well as the virtual selection event.
            # The idle callback runs after ttk has completed its native selection.
            tree.bind("<ButtonRelease-1>", lambda e, a=app: self.on_tree_click(a, e), add="+")
            tree.bind("<Return>", lambda _e: self.run_selected())
            tree.bind("<Double-1>", lambda _e: self.run_selected())
            self.trees[app] = tree

        detail = ttk.LabelFrame(body, text="工具說明", padding=11, width=285); detail.pack(side="right", fill="y", padx=(12, 0)); detail.pack_propagate(False)
        self.detail_name = ttk.Label(detail, text="請選擇工具", font=("Microsoft JhengHei UI", 14, "bold"), wraplength=250)
        self.detail_name.pack(anchor="w", pady=(3, 9))
        self.detail_text = tk.Text(detail, wrap="word", height=18, width=32, relief="flat", background=self.cget("background"))
        self.detail_text.pack(fill="both", expand=True)
        self.set_detail("在 CAD 或 SketchUp 清單選取工具，即可查看用途、版本及操作方式。")
        actions = ttk.Frame(detail); actions.pack(fill="x", pady=(8, 0))
        for text, command in (("▶ 執行／開啟", self.run_selected), ("安裝／啟用外掛", self.install_selected),
                              ("編輯工具說明", self.edit_selected), ("停用／移除安裝", self.disable_selected),
                              ("從清單移除", self.remove_selected), ("隔離區還原", self.restore_quarantine)):
            ttk.Button(actions, text=text, command=command).pack(fill="x", pady=2)
        self.status = tk.StringVar(value="就緒｜請新增工具，或選取既有工具。")
        ttk.Label(self, textvariable=self.status, relief="sunken", anchor="w", padding=5).pack(fill="x", side="bottom")

    def set_detail(self, text):
        self.detail_text.configure(state="normal"); self.detail_text.delete("1.0", "end")
        self.detail_text.insert("1.0", text); self.detail_text.configure(state="disabled")

    def refresh_lists(self):
        """Refresh visible rows and reconcile installed status with actual managed files."""
        changed = False
        for p in self.tools:
            target = p.get("installed_to")
            if target:
                app = p.get("app")
                try:
                    managed = self.managed_install_dir(app)
                    if not managed.is_dir():
                        continue
                    resolved = Path(target).expanduser().resolve()
                    actual = resolved.is_file() and is_within(resolved, managed)
                except (OSError, ValueError, TypeError):
                    # Invalid/missing configuration is not proof that an install vanished.
                    continue
                if bool(p.get("enabled")) != actual:
                    p["enabled"] = actual
                    if not actual:
                        p.pop("installed_to", None)
                    changed = True
        if changed:
            self.save_db()
        self.render_lists()
        self.status.set("清單已更新｜已重新整理工具資料與安裝狀態。")

    def render_lists(self):
        term = self.query.get().strip().casefold()
        visible_selected = False
        for app, tree in self.trees.items():
            tree.delete(*tree.get_children())
            for i, p in enumerate(self.tools):
                if p.get("app") != app:
                    continue
                searchable = " ".join(str(p.get(k, "")) for k in ("name", "version", "description", "category")).casefold()
                if term and term not in searchable:
                    continue
                iid = str(i)
                status = "已安裝／啟用" if p.get("enabled") else "未安裝"
                kind = "外掛" if Path(str(p.get("file", ""))).suffix.lower() in CAD_EXTS | SK_EXTS else "獨立程式"
                tree.insert("", "end", iid=iid, values=(p.get("name", "未命名工具"), p.get("version", "—"), status, kind))
                if self.selected_index == i:
                    visible_selected = True
        if visible_selected and self.selected_index is not None:
            p = self.tools[self.selected_index]
            tree = self.trees.get(p.get("app"))
            if tree and tree.exists(str(self.selected_index)):
                tree.selection_set(str(self.selected_index))
                tree.focus(str(self.selected_index))
        elif self.selected_index is not None:
            self.selected_index = None
            self.detail_name.configure(text="請選擇工具")
            self.set_detail("在 CAD 或 SketchUp 清單選取工具，即可查看用途、版本及操作方式。")

    def on_tree_click(self, app, event):
        tree = self.trees[app]
        row = tree.identify_row(event.y)
        if not row or not tree.exists(row):
            return
        try:
            index = int(row)
        except (TypeError, ValueError):
            return
        if not (0 <= index < len(self.tools)) or self.tools[index].get("app") != app:
            return
        # Explicitly synchronize ttk's selection, focus, detail panel and action target.
        tree.selection_set(row)
        tree.focus(row)
        self.select_tool(index, update_tree=False)

    def on_tree_select(self, app):
        tree = self.trees[app]
        picked = tree.selection()
        if not picked:
            return
        try:
            index = int(picked[0])
        except (ValueError, TypeError):
            return
        if 0 <= index < len(self.tools) and self.tools[index].get("app") == app:
            self.select_tool(index, update_tree=False)

    def select_tool(self, index, update_tree=True):
        if index is None or not 0 <= index < len(self.tools):
            return
        self.selected_index = index
        p = self.tools[index]
        tree = self.trees.get(p.get("app"))
        if update_tree and tree and tree.exists(str(index)):
            tree.selection_set(str(index))
            tree.focus(str(index))
        self.detail_name.configure(text=p.get("name", "工具"))
        usage = p.get("usage") or self.default_usage(p)
        self.set_detail(f"分類：{p.get('app', '工具')}\n版本：{p.get('version', '—')}\n狀態：{'已安裝／啟用' if p.get('enabled') else '未安裝'}\n\n用途說明：\n{p.get('description', '尚未填寫用途說明。')}\n\n使用方式：\n{usage}")
        self.status.set(f"已選取：{p.get('name', '工具')}")

    def default_usage(self, p):
        return ("安裝後重新開啟 AutoCAD，或以 APPLOAD 載入外掛。" if p.get("app") == "AutoCAD" else
                "安裝後重新啟動 SketchUp。" if p.get("app") == "SketchUp" else "按「執行／開啟」即可啟動此程式。")

    def add_tool(self, app=None):
        path = filedialog.askopenfilename(title="選擇外掛或程式", filetypes=[("支援格式", "*.lsp *.fas *.vlx *.rb *.exe *.bat *.cmd"), ("所有檔案", "*.*")])
        if not path: return
        src = Path(path); ext = src.suffix.lower()
        if app is None:
            if ext in CAD_EXTS: app = "AutoCAD"
            elif ext in SK_EXTS: app = "SketchUp"
            else:
                app = self.choose_app()
                if not app: return
        if ext in CAD_EXTS and app != "AutoCAD":
            messagebox.showerror("分類不符", "LSP／FAS／VLX 檔案必須加入 AutoCAD 分類。"); return
        if ext in SK_EXTS and app != "SketchUp":
            messagebox.showerror("分類不符", "RB 檔案必須加入 SketchUp 分類。"); return
        name = simpledialog.askstring("工具名稱", "顯示名稱：", initialvalue=src.stem, parent=self) or src.stem
        desc = simpledialog.askstring("簡單說明", "這個工具的用途？", parent=self) or "尚未填寫說明。"
        usage = simpledialog.askstring("操作方式", "簡單操作方式（可留空）：", parent=self) or ""
        version = simpledialog.askstring("版本", "版本（可留空）：", parent=self) or "—"
        folder = STORE / app; folder.mkdir(parents=True, exist_ok=True)
        dest = self.unique_store_path(folder, src.name)
        try: shutil.copy2(src, dest)
        except OSError as e: messagebox.showerror("新增失敗", str(e)); return
        self.tools.append({"app": app, "category": app, "name": name, "version": version, "description": desc, "usage": usage,
                           "file": str(dest.relative_to(HOME)), "enabled": False})
        self.save_db(); self.render_lists(); self.select_tool(len(self.tools)-1); self.status.set(f"已新增工具：{name}")

    def choose_app(self):
        result = {"app": None}; win = tk.Toplevel(self); win.title("選擇工具分類"); win.transient(self); win.grab_set()
        ttk.Label(win, text="請選擇要加入的分類：", padding=12).pack()
        row = ttk.Frame(win, padding=8); row.pack()
        for app, label in (("AutoCAD", "AutoCAD"), ("SketchUp", "SketchUp")):
            ttk.Button(row, text=label, command=lambda a=app: (result.update(app=a), win.destroy())).pack(side="left", padx=6)
        self.wait_window(win); return result["app"]

    @staticmethod
    def unique_store_path(folder, name):
        path = folder / name
        if not path.exists(): return path
        stem, suffix = path.stem, path.suffix
        n = 2
        while (folder / f"{stem}_{n}{suffix}").exists(): n += 1
        return folder / f"{stem}_{n}{suffix}"

    def save_db(self): write_json(DB, self.tools)

    def get_selected(self): return self.selected_index

    def run_selected(self):
        i = self.get_selected()
        if i is None: messagebox.showinfo("請選擇工具", "請先選取一列工具。"); return
        self.run_tool(i)

    def run_tool(self, i):
        p = self.tools[i]; src = self.store_path(p)
        try:
            if not src.is_file(): raise FileNotFoundError(src)
            ext = src.suffix.lower()
            if ext == ".exe": subprocess.Popen([str(src)], cwd=str(src.parent))
            elif ext in (".bat", ".cmd"): subprocess.Popen(["cmd", "/c", str(src)], cwd=str(src.parent))
            elif p.get("app") in ("AutoCAD", "SketchUp"):
                self.select_tool(i); messagebox.showinfo("外掛工具", "請先按「安裝／啟用外掛」，再於對應軟體載入使用。"); return
            else: os.startfile(str(src))
            self.status.set(f"已啟動：{p.get('name', '工具')}")
        except Exception as e: messagebox.showerror("無法執行", str(e))

    def store_path(self, p):
        candidate = (HOME / str(p.get("file", ""))).resolve()
        if not is_within(candidate, STORE): raise ValueError("管理庫檔案路徑不在 plugins 管理目錄內，已拒絕操作。")
        return candidate

    def managed_install_dir(self, app):
        base = Path(self.cfg.get("autocad_support" if app == "AutoCAD" else "sketchup_plugins", "")).expanduser().resolve()
        if not base.is_dir(): raise FileNotFoundError("請先設定有效的軟體安裝資料夾。")
        return base / "DesignToolManager"

    def install_selected(self):
        i = self.get_selected()
        if i is None: messagebox.showinfo("請選擇工具", "請先選取一列工具。"); return
        p = self.tools[i]
        try:
            src = self.store_path(p)
            if not src.is_file(): raise FileNotFoundError(src)
            if src.suffix.lower() in RUN_EXTS:
                messagebox.showinfo("獨立工具", "EXE/BAT/CMD 不需安裝外掛；可直接按「執行／開啟」。"); return
            app = p.get("app")
            if app not in ("AutoCAD", "SketchUp"):
                messagebox.showinfo("獨立工具", "獨立程式不需安裝外掛；可直接按「執行／開啟」。"); return
            ext = src.suffix.lower()
            if app == "AutoCAD" and ext not in CAD_EXTS: raise ValueError("AutoCAD 外掛需為 LSP、FAS 或 VLX 檔案。")
            if app == "SketchUp" and ext not in SK_EXTS: raise ValueError("SketchUp 外掛需為 RB 檔案。")
            destdir = self.managed_install_dir(app); destdir.mkdir(parents=True, exist_ok=True)
            dest = destdir / src.name
            if dest.exists() and not is_within(dest, destdir): raise ValueError("安裝目的地不在管理器目錄內。")
            shutil.copy2(src, dest)
            if app == "AutoCAD": self.install_acad_loader(Path(self.cfg["autocad_support"]).resolve(), destdir)
            else: self.install_sketchup_loader(Path(self.cfg["sketchup_plugins"]).resolve(), destdir)
            p["enabled"] = True; p["installed_to"] = str(dest.resolve())
            self.save_db(); self.render_lists(); self.select_tool(i)
            messagebox.showinfo("安裝完成", f"已複製至管理器專用目錄：\n{dest}\n\n請重新啟動對應軟體。")
        except Exception as e: messagebox.showerror("安裝失敗", str(e))

    def install_acad_loader(self, support, destdir):
        loader = support / "acaddoc.lsp"
        old = loader.read_text(encoding="mbcs", errors="ignore") if loader.exists() else ""
        if BEGIN in old:
            a = old.find(BEGIN); b = old.find(END, a)
            if b >= 0: old = old[:a] + old[b + len(END):]
        elif loader.exists():
            backup = loader.with_suffix(".lsp.dtm-backup")
            if not backup.exists(): shutil.copy2(loader, backup)
        folder = str(destdir).replace("\\", "/").replace('"', '')
        block = f'\n{BEGIN}\n(foreach ext (list "*.lsp" "*.fas" "*.vlx") (foreach f (vl-directory-files "{folder}" ext 1) (load (strcat "{folder}/" f) nil)))\n{END}\n'
        loader.write_text(old + block, encoding="mbcs", errors="ignore")

    def install_sketchup_loader(self, plugin_root, destdir):
        # SketchUp only discovers top-level Ruby files; this manager-owned shim
        # loads Ruby plugins from its dedicated subdirectory.
        loader = plugin_root / "DesignToolManager_Autoload.rb"
        if loader.exists():
            text = loader.read_text(encoding="utf-8", errors="replace")
            if "DESIGN TOOL MANAGER AUTOLOAD" not in text:
                raise FileExistsError(f"保留既有檔案，未覆寫：{loader}")
        folder = str(destdir.resolve()).replace("\\", "/").replace("'", "\\'")
        loader.write_text("# DESIGN TOOL MANAGER AUTOLOAD\nDir.glob('" + folder + "/*.rb').each { |f| load f }\n", encoding="utf-8")

    def edit_selected(self):
        i = self.get_selected()
        if i is None: messagebox.showinfo("請選擇工具", "請先選取一列工具。"); return
        p = self.tools[i]
        for key, label in (("name", "工具名稱"), ("description", "用途說明"), ("usage", "操作方式"), ("version", "版本")):
            val = simpledialog.askstring("編輯工具資料", label, initialvalue=p.get(key, ""), parent=self)
            if val is not None: p[key] = val
        self.save_db(); self.render_lists(); self.select_tool(i)

    def quarantine_file(self, target, allowed_root, *, app="", tool_name="", kind="file"):
        """Move one validated managed file to quarantine and record its restore path."""
        raw = Path(target).expanduser()
        if not raw.exists() and not raw.is_symlink():
            return None
        root = Path(allowed_root).expanduser().resolve(strict=False)
        resolved = validate_managed_file(raw, root)
        quarantine = (DATA / "quarantine").resolve(strict=False)
        quarantine.mkdir(parents=True, exist_ok=True)
        if not is_within(quarantine, DATA):
            raise ValueError("隔離區路徑異常，已拒絕移除。")
        stamp = time.strftime("%Y%m%d-%H%M%S")
        dest = self.unique_store_path(quarantine, f"{stamp}_{resolved.name}")
        record = {
            "quarantine_path": str(dest.resolve(strict=False)),
            "original_path": str(resolved),
            "app": app,
            "tool_name": tool_name,
            "kind": kind,
            "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        }
        manifest_path = DATA / "quarantine_index.json"
        records = read_json(manifest_path, [])
        if not isinstance(records, list):
            records = []
        shutil.move(str(resolved), str(dest))
        try:
            records.append(record)
            write_json(manifest_path, records)
        except Exception:
            if dest.exists() and not resolved.exists():
                shutil.move(str(dest), str(resolved))
            raise
        return dest

    def restore_quarantine(self):
        """Show quarantined files and restore only to validated manager-owned roots."""
        manifest_path = DATA / "quarantine_index.json"
        records = read_json(manifest_path, [])
        if not isinstance(records, list) or not records:
            messagebox.showinfo("隔離區還原", "目前沒有可還原的隔離檔案。")
            return
        win = tk.Toplevel(self)
        win.title("隔離區還原")
        win.geometry("680x360")
        win.transient(self)
        ttk.Label(win, text="選取檔案後按「還原」。只會還原到原本的管理器目錄。", padding=10).pack(anchor="w")
        listing = tk.Listbox(win, height=12)
        listing.pack(fill="both", expand=True, padx=10, pady=5)
        for item in records:
            listing.insert("end", f"{item.get('created_at','')}｜{item.get('tool_name','工具')}｜{Path(item.get('original_path','')).name}")
        def restore():
            selected = listing.curselection()
            if not selected:
                messagebox.showinfo("請選擇檔案", "請先選取一筆隔離紀錄。", parent=win)
                return
            index = selected[0]
            item = records[index]
            try:
                qroot = (DATA / "quarantine").resolve(strict=False)
                quarantined = validate_managed_file(item.get("quarantine_path", ""), qroot)
                original = Path(item.get("original_path", "")).expanduser()
                app = item.get("app")
                allowed_roots = [STORE.resolve(strict=False)]
                if app in ("AutoCAD", "SketchUp"):
                    allowed_roots.append(self.managed_install_dir(app))
                allowed_root = next((r for r in allowed_roots if is_within(original, r)), None)
                if allowed_root is None:
                    raise ValueError("原始路徑不屬於管理器管理目錄，拒絕還原。")
                original = original.resolve(strict=False)
                if original.exists() or original.is_symlink():
                    raise FileExistsError(f"還原目的地已存在，為避免覆蓋而停止：{original}")
                original.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(quarantined), str(original))
                updated = records[:index] + records[index + 1:]
                try:
                    write_json(manifest_path, updated)
                except Exception:
                    shutil.move(str(original), str(quarantined))
                    raise
                messagebox.showinfo("還原完成", f"已還原至：\\n{original}", parent=win)
                win.destroy()
                self.status.set("隔離檔案已還原。")
            except Exception as exc:
                messagebox.showerror("還原失敗", str(exc), parent=win)
        buttons = ttk.Frame(win, padding=10)
        buttons.pack(fill="x")
        ttk.Button(buttons, text="還原選取檔案", command=restore).pack(side="right")
        ttk.Button(buttons, text="關閉", command=win.destroy).pack(side="right", padx=6)

    def safe_unlink_installed(self, p):
        target = p.get("installed_to")
        if not target:
            return None
        app = p.get("app")
        if app not in ("AutoCAD", "SketchUp"):
            raise ValueError("不明的安裝分類，拒絕移除安裝檔。")
        managed = self.managed_install_dir(app)
        candidate = validate_managed_file(target, managed, must_exist=False)
        # The installer writes one file directly under this dedicated folder.
        if candidate.parent != managed.resolve(strict=False):
            raise ValueError("安裝檔不在管理器專用目錄第一層，已拒絕移除。")
        if not candidate.exists():
            return None
        return self.quarantine_file(candidate, managed, app=app, tool_name=p.get("name", ""), kind="installed")

    def disable_selected(self):
        i = self.get_selected()
        if i is None: messagebox.showinfo("請選擇工具", "請先選取一列工具。"); return
        p = self.tools[i]
        try:
            self.safe_unlink_installed(p)
            p["enabled"] = False; p.pop("installed_to", None)
            self.save_db(); self.render_lists(); self.select_tool(i)
            self.status.set("已停用外掛；安裝副本已移至 data\\quarantine，管理庫副本與原始來源檔均保留。")
        except Exception as e: messagebox.showerror("停用失敗", str(e))

    def remove_selected(self):
        i = self.get_selected()
        if i is None:
            messagebox.showinfo("請選擇工具", "請先選取一列工具。")
            return
        p = self.tools[i]
        if not messagebox.askyesno(
            "確認移除",
            f"將「{p.get('name', '工具')}」從清單移除？\\n\\n"
            "管理庫副本及管理器安裝副本會移至 data\\\\quarantine 隔離區，不會直接永久刪除。\\n"
            "使用者原始來源檔不會刪除。"
        ):
            return
        moved = []
        removed_record = False
        try:
            # Validate every managed path before moving anything.
            src = self.store_path(p)
            target = p.get("installed_to")
            if target:
                app = p.get("app")
                if app not in ("AutoCAD", "SketchUp"):
                    raise ValueError("不明的安裝分類，拒絕移除安裝檔。")
                if not is_within(Path(target).expanduser().resolve(), self.managed_install_dir(app)):
                    raise ValueError("安裝檔不在管理器專用目錄內，已保留該檔案。")
            installed = self.safe_unlink_installed(p)
            if installed:
                moved.append((installed, Path(target)))
            if src.is_file():
                moved_src = self.quarantine_file(src, STORE, app=p.get("app", ""), tool_name=p.get("name", ""), kind="library")
                if moved_src:
                    moved.append((moved_src, src))
            self.tools.pop(i)
            removed_record = True
            self.save_db()
            self.selected_index = None
            self.render_lists()
            self.detail_name.configure(text="請選擇工具")
            self.set_detail("在 CAD 或 SketchUp 清單選取工具查看說明。")
            self.status.set(f"已移除工具；{len(moved)} 個檔案已移至隔離區，可手動復原。")
        except Exception as e:
            if removed_record:
                self.tools.insert(i, p)
            # Best-effort rollback: restore quarantined files to their original managed paths.
            restored_quarantine_paths = []
            for quarantined, original in reversed(moved):
                try:
                    if quarantined.exists() and not original.exists():
                        original.parent.mkdir(parents=True, exist_ok=True)
                        shutil.move(str(quarantined), str(original))
                        restored_quarantine_paths.append(str(quarantined.resolve(strict=False)))
                except OSError:
                    pass
            if restored_quarantine_paths:
                manifest_path = DATA / "quarantine_index.json"
                records = read_json(manifest_path, [])
                if isinstance(records, list):
                    write_json(manifest_path, [
                        item for item in records
                        if item.get("quarantine_path") not in restored_quarantine_paths
                    ])
            messagebox.showerror("移除失敗", f"{e}\\n已嘗試還原本次移動的檔案。")

    def launch_app(self, key):
        exe = self.cfg.get(key, "")
        if not exe or not Path(exe).is_file(): messagebox.showwarning("尚未設定", "請先到「程式路徑設定」設定軟體執行檔。"); return
        subprocess.Popen([exe], cwd=str(Path(exe).parent))

    def settings_dialog(self):
        win = tk.Toplevel(self); win.title("程式路徑設定"); win.geometry("760x270"); win.transient(self)
        fields = [("autocad_support", "AutoCAD Support 資料夾", False), ("sketchup_plugins", "SketchUp Plugins 資料夾", False), ("autocad_exe", "AutoCAD 執行檔", True), ("sketchup_exe", "SketchUp 執行檔", True)]
        values = {}
        for row, (key, label, is_file) in enumerate(fields):
            ttk.Label(win, text=label, width=25).grid(row=row, column=0, padx=10, pady=7, sticky="w")
            var = tk.StringVar(value=self.cfg.get(key, "")); values[key] = var
            ttk.Entry(win, textvariable=var).grid(row=row, column=1, padx=5, sticky="ew")
            def browse(file_mode=is_file, v=var):
                chosen = filedialog.askopenfilename(filetypes=[("EXE", "*.exe")]) if file_mode else filedialog.askdirectory()
                if chosen: v.set(chosen)
            ttk.Button(win, text="瀏覽", command=browse).grid(row=row, column=2, padx=8)
        win.columnconfigure(1, weight=1)
        def save():
            self.cfg = {k: v.get().strip() for k, v in values.items()}; write_json(CFG, self.cfg)
            messagebox.showinfo("完成", "設定已儲存。", parent=win); win.destroy()
        ttk.Button(win, text="儲存設定", command=save).grid(row=4, column=1, sticky="e", pady=10)

    def create_desktop_launcher(self):
        desktop = Path.home() / "Desktop"
        if not desktop.exists(): messagebox.showerror("找不到桌面", str(desktop)); return
        if getattr(sys, "frozen", False): content = f'@echo off\nstart "" "{Path(sys.executable).resolve()}"\n'
        else: content = f'@echo off\ncd /d "{HOME}"\npy -3 "{HOME / "DesignToolManager.py"}"\nif errorlevel 1 pause\n'
        target = desktop / "Design Tool Manager.bat"; target.write_text(content, encoding="utf-8")
        messagebox.showinfo("完成", f"桌面啟動檔已建立：\n{target}")


if __name__ == "__main__":
    ToolManager().mainloop()
