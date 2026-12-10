# -*- coding: utf-8 -*-
"""Design Tool Manager v2.0 - visual launcher for CAD / SketchUp plugins."""
import os, sys, json, shutil, subprocess, tkinter as tk
from pathlib import Path
from tkinter import ttk, filedialog, messagebox, simpledialog

ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
# When frozen, keep editable data beside the EXE, not inside the temporary bundle.
HOME = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
DATA = HOME / "data"
STORE = HOME / "plugins"
CFG = DATA / "settings.json"
DB = DATA / "plugins.json"
BEGIN = "; >>> DESIGN TOOL MANAGER AUTOLOAD >>>"
END = "; <<< DESIGN TOOL MANAGER AUTOLOAD <<<"

def read_json(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default

def write_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")

class ToolManager(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Design Tool Manager｜CAD / SketchUp 工具中心")
        self.geometry("1080x720")
        self.minsize(900, 600)
        DATA.mkdir(exist_ok=True)
        STORE.mkdir(exist_ok=True)
        self.cfg = read_json(CFG, {
            "autocad_support": "",
            "sketchup_plugins": str(Path(os.getenv("APPDATA", "")) / "SketchUp/SketchUp 2021/SketchUp/Plugins"),
            "autocad_exe": "",
            "sketchup_exe": ""
        })
        self.tools = read_json(DB, [])
        self.query = tk.StringVar()
        self.build_ui()
        self.render_cards()

    def build_ui(self):
        style = ttk.Style(self)
        try:
            style.theme_use("vista")
        except Exception:
            pass
        header = tk.Frame(self, padx=18, pady=14)
        header.pack(fill="x")
        tk.Label(header, text="DESIGN TOOL MANAGER", font=("Microsoft JhengHei UI", 19, "bold")).pack(anchor="w")
        tk.Label(header, text="外掛與工具集中管理｜點選即可執行｜可隨時新增", font=("Microsoft JhengHei UI", 10), fg="#555").pack(anchor="w", pady=(3, 0))

        top = ttk.Frame(self, padding=(16, 4, 16, 10))
        top.pack(fill="x")
        ttk.Button(top, text="開啟 AutoCAD", command=lambda: self.launch_app("autocad_exe")).pack(side="left", padx=(0, 6))
        ttk.Button(top, text="開啟 SketchUp", command=lambda: self.launch_app("sketchup_exe")).pack(side="left", padx=6)
        ttk.Button(top, text="＋ 新增工具", command=self.add_tool).pack(side="left", padx=12)
        ttk.Button(top, text="程式路徑設定", command=self.settings_dialog).pack(side="right", padx=4)
        ttk.Button(top, text="建立桌面捷徑", command=self.create_desktop_launcher).pack(side="right", padx=4)

        searchrow = ttk.Frame(self, padding=(16, 0, 16, 6))
        searchrow.pack(fill="x")
        ttk.Label(searchrow, text="搜尋工具：").pack(side="left")
        entry = ttk.Entry(searchrow, textvariable=self.query, width=34)
        entry.pack(side="left")
        entry.bind("<KeyRelease>", lambda e: self.render_cards())
        ttk.Label(searchrow, text="  點選卡片查看說明；雙擊或按「執行」啟動。", foreground="#666").pack(side="left", padx=10)

        main = ttk.Frame(self, padding=(16, 6, 16, 12))
        main.pack(fill="both", expand=True)
        left = ttk.LabelFrame(main, text="我的工具", padding=10)
        left.pack(side="left", fill="both", expand=True)
        self.canvas = tk.Canvas(left, highlightthickness=0)
        self.scroll = ttk.Scrollbar(left, orient="vertical", command=self.canvas.yview)
        self.card_frame = ttk.Frame(self.canvas)
        self.card_frame.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.create_window((0, 0), window=self.card_frame, anchor="nw")
        self.canvas.configure(yscrollcommand=self.scroll.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.scroll.pack(side="right", fill="y")

        right = ttk.LabelFrame(main, text="工具說明", padding=12, width=290)
        right.pack(side="right", fill="y", padx=(12, 0))
        right.pack_propagate(False)
        self.detail_icon = tk.Label(right, text="▣", font=("Segoe UI Symbol", 30), fg="#2b6cb0")
        self.detail_icon.pack(anchor="w")
        self.detail_name = ttk.Label(right, text="請選擇工具", font=("Microsoft JhengHei UI", 14, "bold"), wraplength=250)
        self.detail_name.pack(anchor="w", pady=(5, 10))
        self.detail_text = tk.Text(right, wrap="word", height=18, width=32, relief="flat", background=self.cget("background"))
        self.detail_text.pack(fill="both", expand=True)
        self.set_detail("在左側選擇工具，即可查看用途、版本及簡單操作方式。")
        actions = ttk.Frame(right)
        actions.pack(fill="x", pady=(8, 0))
        ttk.Button(actions, text="▶ 執行／開啟", command=self.run_selected).pack(fill="x", pady=3)
        ttk.Button(actions, text="安裝／啟用外掛", command=self.install_selected).pack(fill="x", pady=3)
        ttk.Button(actions, text="編輯工具說明", command=self.edit_selected).pack(fill="x", pady=3)
        ttk.Button(actions, text="停用／移除安裝", command=self.disable_selected).pack(fill="x", pady=3)
        ttk.Button(actions, text="從清單移除", command=self.remove_selected).pack(fill="x", pady=3)

        self.status = tk.StringVar(value="就緒｜請新增工具，或選取既有工具。")
        ttk.Label(self, textvariable=self.status, relief="sunken", anchor="w", padding=5).pack(fill="x", side="bottom")

    def set_detail(self, text):
        self.detail_text.configure(state="normal")
        self.detail_text.delete("1.0", "end")
        self.detail_text.insert("1.0", text)
        self.detail_text.configure(state="disabled")

    def render_cards(self):
        for child in self.card_frame.winfo_children():
            child.destroy()
        term = self.query.get().strip().lower()
        visible = [(i, p) for i, p in enumerate(self.tools)
                   if not term or term in (p.get("name","") + p.get("description","") + p.get("category","")).lower()]
        if not visible:
            ttk.Label(self.card_frame, text="目前沒有符合的工具。按「新增工具」加入第一個工具。", padding=20).grid(row=0, column=0, sticky="w")
            return
        for pos, (idx, tool) in enumerate(visible):
            row, col = divmod(pos, 3)
            card = tk.Frame(self.card_frame, bd=1, relief="solid", padx=10, pady=9, width=205, height=132, bg="#f8fafc")
            card.grid(row=row, column=col, padx=7, pady=7, sticky="n")
            card.grid_propagate(False)
            icon = tool.get("icon", self.icon_for(tool))
            label_icon = tk.Label(card, text=icon, font=("Segoe UI Symbol", 22), bg="#f8fafc", fg="#245b8f")
            label_icon.pack(anchor="w")
            title = tk.Label(card, text=tool.get("name", "未命名工具"), font=("Microsoft JhengHei UI", 10, "bold"), bg="#f8fafc", anchor="w")
            title.pack(fill="x")
            category = tool.get("category", tool.get("app", "工具"))
            sub = tk.Label(card, text=f"{category}｜{'已安裝' if tool.get('enabled') else '待安裝/可執行'}", font=("Microsoft JhengHei UI", 8), fg="#555", bg="#f8fafc", anchor="w")
            sub.pack(fill="x", pady=(3, 0))
            for widget in (card, label_icon, title, sub):
                widget.bind("<Button-1>", lambda e, n=idx: self.select_tool(n))
                widget.bind("<Double-Button-1>", lambda e, n=idx: self.run_tool(n))
        self.card_frame.update_idletasks()
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def icon_for(self, tool):
        app = tool.get("app", "")
        return "▤" if app == "AutoCAD" else "◇" if app == "SketchUp" else "▶"

    def select_tool(self, index):
        self.selected_index = index
        p = self.tools[index]
        self.detail_name.configure(text=p.get("name", "工具"))
        self.detail_icon.configure(text=p.get("icon", self.icon_for(p)))
        desc = p.get("description", "尚未填寫用途說明。")
        usage = p.get("usage", "") or self.default_usage(p)
        self.set_detail(
            f"類別：{p.get('category', p.get('app','工具'))}\n"
            f"版本：{p.get('version','—')}\n"
            f"狀態：{'已安裝／啟用' if p.get('enabled') else '尚未安裝'}\n\n"
            f"用途說明：\n{desc}\n\n使用方式：\n{usage}"
        )
        self.status.set(f"已選取：{p.get('name','工具')}")

    def default_usage(self, p):
        if p.get("app") == "AutoCAD":
            return "先按「安裝／啟用外掛」，再重新開啟 AutoCAD 圖面。若軟體已開啟，依外掛需求使用 APPLOAD 載入。"
        if p.get("app") == "SketchUp":
            return "先按「安裝／啟用外掛」，再重新啟動 SketchUp。"
        return "按「執行／開啟」即可啟動此程式。"

    def add_tool(self):
        path = filedialog.askopenfilename(title="選擇外掛或程式", filetypes=[
            ("支援格式", "*.lsp *.fas *.vlx *.rb *.exe *.bat *.cmd"),
            ("所有檔案", "*.*")])
        if not path:
            return
        src = Path(path); ext = src.suffix.lower()
        app = "AutoCAD" if ext in (".lsp", ".fas", ".vlx") else "SketchUp" if ext == ".rb" else "獨立工具"
        name = simpledialog.askstring("工具名稱", "顯示名稱：", initialvalue=src.stem, parent=self) or src.stem
        desc = simpledialog.askstring("簡單說明", "這個工具的用途？", parent=self) or "尚未填寫說明。"
        usage = simpledialog.askstring("操作方式", "簡單操作方式（可留空）：", parent=self) or ""
        version = simpledialog.askstring("版本", "版本（可留空）：", parent=self) or "—"
        icon = simpledialog.askstring("圖示", "卡片圖示（可留空，例如 ▤、◇、▶、▣）：", parent=self) or ""
        folder = STORE / ("AutoCAD" if app == "AutoCAD" else "SketchUp" if app == "SketchUp" else "獨立工具")
        folder.mkdir(parents=True, exist_ok=True)
        dest = folder / src.name
        if dest.exists() and not messagebox.askyesno("同名檔案", "管理庫已有同名檔案，要覆蓋嗎？"):
            return
        shutil.copy2(src, dest)
        self.tools.append({"app": app, "category": app, "name": name, "version": version,
                           "description": desc, "usage": usage, "icon": icon,
                           "file": str(dest.relative_to(HOME)), "enabled": False})
        self.save_db()
        self.render_cards()
        self.status.set(f"已新增工具：{name}")

    def save_db(self):
        write_json(DB, self.tools)

    def get_selected(self):
        return getattr(self, "selected_index", None)

    def run_selected(self):
        i = self.get_selected()
        if i is None:
            messagebox.showinfo("請選擇工具", "請先點選一張工具卡片。"); return
        self.run_tool(i)

    def run_tool(self, i):
        p = self.tools[i]; src = HOME / p.get("file", "")
        ext = src.suffix.lower()
        try:
            if ext in (".exe", ".bat", ".cmd"):
                if not src.exists(): raise FileNotFoundError(src)
                if ext == ".exe": subprocess.Popen([str(src)], cwd=str(src.parent))
                else: subprocess.Popen(["cmd", "/c", str(src)], cwd=str(src.parent))
                self.status.set(f"已啟動：{p['name']}")
            elif p.get("app") == "AutoCAD":
                if not src.exists(): raise FileNotFoundError(src)
                self.select_tool(i)
                messagebox.showinfo("AutoCAD 外掛", "這是 AutoCAD 外掛檔。請先按「安裝／啟用外掛」，再於 AutoCAD 載入使用。")
            elif p.get("app") == "SketchUp":
                if not src.exists(): raise FileNotFoundError(src)
                self.select_tool(i)
                messagebox.showinfo("SketchUp 外掛", "這是 SketchUp Ruby 外掛。請先按「安裝／啟用外掛」，重新啟動 SketchUp 後使用。")
            else:
                if not src.exists(): raise FileNotFoundError(src)
                os.startfile(str(src))
        except Exception as e:
            messagebox.showerror("無法執行", str(e))

    def install_selected(self):
        i = self.get_selected()
        if i is None:
            messagebox.showinfo("請選擇工具", "請先點選一張工具卡片。"); return
        p = self.tools[i]; src = HOME / p["file"]
        if not src.exists():
            messagebox.showerror("檔案不存在", str(src)); return
        try:
            if p.get("app") == "AutoCAD":
                support = Path(self.cfg.get("autocad_support", ""))
                if not support.is_dir():
                    messagebox.showwarning("需要設定路徑", "請先設定 AutoCAD Support 資料夾。"); return
                destdir = support / "DesignToolManager"; destdir.mkdir(exist_ok=True)
                dest = destdir / src.name; shutil.copy2(src, dest)
                self.install_acad_loader(support, destdir)
            elif p.get("app") == "SketchUp":
                destdir = Path(self.cfg.get("sketchup_plugins", ""))
                if not destdir.is_dir():
                    messagebox.showwarning("需要設定路徑", "請先設定 SketchUp Plugins 資料夾。"); return
                dest = destdir / src.name; shutil.copy2(src, dest)
            else:
                messagebox.showinfo("獨立工具", "EXE/BAT/CMD 不需安裝外掛；可直接按「執行／開啟」。"); return
            p["enabled"] = True; p["installed_to"] = str(dest)
            self.save_db(); self.render_cards(); self.select_tool(i)
            messagebox.showinfo("安裝完成", f"已複製至：\n{dest}\n\n請重新啟動對應軟體。")
        except Exception as e:
            messagebox.showerror("安裝失敗", str(e))

    def install_acad_loader(self, support, destdir):
        loader = support / "acaddoc.lsp"
        old = loader.read_text(encoding="mbcs", errors="ignore") if loader.exists() else ""
        if BEGIN in old:
            a = old.find(BEGIN); b = old.find(END, a)
            if b >= 0: old = old[:a] + old[b + len(END):]
        elif loader.exists():
            backup = loader.with_suffix(".lsp.dtm-backup")
            if not backup.exists(): shutil.copy2(loader, backup)
        folder = str(destdir).replace("\\", "/")
        block = f'\n{BEGIN}\n(foreach f (vl-directory-files "{folder}" "*.lsp" 1) (load (strcat "{folder}/" f) nil))\n{END}\n'
        loader.write_text(old + block, encoding="mbcs", errors="ignore")

    def edit_selected(self):
        i = self.get_selected()
        if i is None:
            messagebox.showinfo("請選擇工具", "請先點選一張工具卡片。"); return
        p = self.tools[i]
        for key, label in (("name", "工具名稱"), ("description", "用途說明"), ("usage", "操作方式"), ("version", "版本"), ("icon", "卡片圖示")):
            val = simpledialog.askstring("編輯工具資料", label, initialvalue=p.get(key, ""), parent=self)
            if val is not None: p[key] = val
        self.save_db(); self.render_cards(); self.select_tool(i)

    def disable_selected(self):
        i = self.get_selected()
        if i is None:
            messagebox.showinfo("請選擇工具", "請先點選一張工具卡片。"); return
        p = self.tools[i]; dest = p.get("installed_to")
        try:
            if dest and Path(dest).exists(): Path(dest).unlink()
            p["enabled"] = False; p.pop("installed_to", None)
            self.save_db(); self.render_cards(); self.select_tool(i)
        except Exception as e:
            messagebox.showerror("停用失敗", str(e))

    def remove_selected(self):
        i = self.get_selected()
        if i is None:
            messagebox.showinfo("請選擇工具", "請先點選一張工具卡片。"); return
        p = self.tools[i]
        if not messagebox.askyesno("確認移除", f"從工具清單與管理庫移除「{p['name']}」？"):
            return
        dest = p.get("installed_to")
        try:
            if dest and Path(dest).exists(): Path(dest).unlink()
            src = HOME / p["file"]
            if src.exists(): src.unlink()
            self.tools.pop(i); self.save_db()
            self.selected_index = None; self.render_cards()
            self.detail_name.configure(text="請選擇工具"); self.set_detail("在左側選擇工具查看說明。")
        except Exception as e:
            messagebox.showerror("移除失敗", str(e))

    def launch_app(self, key):
        exe = self.cfg.get(key, "")
        if not exe or not Path(exe).exists():
            messagebox.showwarning("尚未設定", "請先到「程式路徑設定」設定軟體執行檔。"); return
        subprocess.Popen([exe], cwd=str(Path(exe).parent))

    def settings_dialog(self):
        win = tk.Toplevel(self); win.title("程式路徑設定"); win.geometry("760x270"); win.transient(self)
        fields = [("autocad_support", "AutoCAD Support 資料夾", False),
                  ("sketchup_plugins", "SketchUp Plugins 資料夾", False),
                  ("autocad_exe", "AutoCAD 執行檔", True),
                  ("sketchup_exe", "SketchUp 執行檔", True)]
        values = {}
        for row, (key, label, is_file) in enumerate(fields):
            ttk.Label(win, text=label, width=25).grid(row=row, column=0, padx=10, pady=7, sticky="w")
            var = tk.StringVar(value=self.cfg.get(key, "")); values[key] = var
            ttk.Entry(win, textvariable=var).grid(row=row, column=1, padx=5, sticky="ew")
            def browse(k=key, file_mode=is_file, v=var):
                p = filedialog.askopenfilename(filetypes=[("EXE", "*.exe")]) if file_mode else filedialog.askdirectory()
                if p: v.set(p)
            ttk.Button(win, text="瀏覽", command=browse).grid(row=row, column=2, padx=8)
        win.columnconfigure(1, weight=1)
        def save():
            self.cfg = {k: v.get().strip() for k, v in values.items()}
            write_json(CFG, self.cfg); messagebox.showinfo("完成", "設定已儲存。", parent=win); win.destroy()
        ttk.Button(win, text="儲存設定", command=save).grid(row=4, column=1, sticky="e", pady=10)

    def create_desktop_launcher(self):
        desktop = Path.home() / "Desktop"
        if not desktop.exists():
            messagebox.showerror("找不到桌面", str(desktop)); return
        if getattr(sys, "frozen", False):
            exe = Path(sys.executable).resolve()
            content = f'@echo off\nstart "" "{exe}"\n'
        else:
            content = f'@echo off\ncd /d "{HOME}"\npy -3 "{HOME / "DesignToolManager.py"}"\nif errorlevel 1 pause\n'
        target = desktop / "Design Tool Manager.bat"
        target.write_text(content, encoding="utf-8")
        messagebox.showinfo("完成", f"桌面啟動檔已建立：\n{target}")

if __name__ == "__main__":
    ToolManager().mainloop()
