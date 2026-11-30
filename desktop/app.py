import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
import threading
import os
import sys
import subprocess
import updater
import queue
import json
from engine import collect
from retry import translate_with_retry
from vision import MODELS, translate_vision, ensure_engine, installed_models
from PIL import Image, ImageTk, ImageOps
import theme
import time
import shortcuts

class App:
    def __init__(self, root):
        self.root = root
        root.title("Lens Desktop | Offline translator")
        root.geometry(f"{min(1450,root.winfo_screenwidth()-40)}x{min(850,root.winfo_screenheight()-100)}")
        root.minsize(1000, 640)
        theme.apply(root)
        self.app_icon = ImageTk.PhotoImage(theme.icon(128))
        self.sidebar_icon = ImageTk.PhotoImage(theme.icon(64))
        root.iconphoto(True, self.app_icon)
        self.started_at = None
        self.log = []
        self.zoom = 1.0
        self.paths = []
        self.results = {}
        self.events = queue.Queue(maxsize=64)
        self.stop = threading.Event()
        self.busy = False
        self.update_busy = False
        self.latest_update = None
        self.update_status = tk.StringVar(value="Checking for updates...")
        self.language = tk.StringVar(value="Auto detect")
        model_file = Path(__file__).resolve().parents[1] / ".lens-model"
        try:
            configured = model_file.read_text().strip()
        except OSError:
            configured = MODELS[0]
        preferred = os.environ.get("LENS_MODEL", configured)
        if preferred not in MODELS:
            preferred = MODELS[0]
        available = installed_models()
        if available and preferred not in available:
            preferred = available[0]
        self.model = tk.StringVar(value=preferred)
        self.preview_path = None
        self.preview_photo = None
        self.status = tk.StringVar(value="Add images and select their source language.")
        shell = ttk.Frame(root)
        shell.pack(fill="both", expand=True)
        nav = ttk.Frame(shell, padding=(12,18))
        nav.pack(side="left", fill="y")
        ttk.Label(nav, image=self.sidebar_icon).pack(anchor="w", pady=(0,10))
        ttk.Label(nav, text="Lens Desktop", style="Heading.TLabel").pack(anchor="w")
        ttk.Label(nav, text="OFFLINE TRANSLATOR", style="Muted.TLabel").pack(anchor="w", pady=(3,24))
        ttk.Button(nav, text="Translate", style="Accent.TButton", command=lambda: self.list.focus_set()).pack(fill="x", pady=4)
        ttk.Button(nav, text="Batch queue", style="Nav.TButton", command=lambda: self.list.focus_set()).pack(fill="x", pady=4)
        ttk.Button(nav, text="AI engine", style="Nav.TButton", command=self.engine_info).pack(fill="x", pady=4)
        ttk.Button(nav, text="Settings / updates", style="Nav.TButton", command=self.settings).pack(fill="x", pady=4)
        ttk.Button(nav, text="Processing log", style="Nav.TButton", command=self.show_log).pack(fill="x", pady=4)
        ttk.Label(nav, text="LOCAL AI / PRIVATE INFERENCE", style="Muted.TLabel", wraplength=160).pack(side="bottom", pady=10)
        workspace = ttk.Frame(shell, padding=(12,16,18,12))
        workspace.pack(side="left", fill="both", expand=True)
        bar = ttk.Frame(workspace)
        bar.pack(fill="x")
        ttk.Label(bar, text="Translation workspace", style="Title.TLabel").pack(anchor="w")
        ttk.Label(bar, text="Translate images into English using your local AI model.", style="Muted.TLabel").pack(anchor="w")
        controls = ttk.Frame(bar)
        controls.pack(fill="x", pady=(12,10))
        self.buttons = []
        for label, cmd in [("Add images", self.add), ("Add folder", self.folder), ("Clear", self.clear), ("Export JSON", self.export), ("Translate pending", self.run)]:
            b = ttk.Button(controls, text=label, command=cmd, style="Accent.TButton" if label == "Translate pending" else "TButton")
            b.pack(side="left", padx=(0,5))
            self.buttons.append(b)
        self.cancel = ttk.Button(controls, text="Cancel", command=self.stop.set, state="disabled")
        self.cancel.pack(side="left")
        self.update_button = ttk.Button(nav, text="Check for updates", style="Compact.TButton", command=self.check_updates)
        self.update_button.pack(fill="x", pady=(18,4))
        ttk.Label(nav, textvariable=self.update_status, style="Muted.TLabel", wraplength=155).pack(anchor="w")
        selectors = ttk.Frame(bar)
        selectors.pack(fill="x", pady=(0,8))
        ttk.Label(selectors, text="Source language").pack(side="left", padx=(0,6))
        self.combo = ttk.Combobox(selectors, textvariable=self.language, values=["Auto detect", "Korean", "Japanese", "Chinese", "Spanish", "French", "German", "Arabic", "Hebrew", "Russian", "English"], state="readonly")
        self.combo.pack(side="left", padx=(0,16))
        self.combo.bind("<<ComboboxSelected>>", self.change_language)
        ttk.Label(selectors, text="AI model").pack(side="left", padx=(0,6))
        self.model_combo = ttk.Combobox(selectors, textvariable=self.model, values=MODELS, state="readonly", width=28)
        self.model_combo.pack(side="left")
        self.model_combo.bind("<<ComboboxSelected>>", self.change_language)
        pane = ttk.Panedwindow(workspace, orient="horizontal")
        pane.pack(fill="both", expand=True, pady=(8,0))
        left = ttk.Frame(pane, padding=(8,4,8,8), style="Card.TFrame")
        self.queue_title = tk.StringVar(value="Images (0)")
        ttk.Label(left, textvariable=self.queue_title, style="CardHeading.TLabel").pack(anchor="w", pady=8)
        self.list = tk.Listbox(left, exportselection=False, width=16, font=("Segoe UI",10), bg=theme.FIELD, fg=theme.TEXT, selectbackground="#176183", selectforeground=theme.TEXT, relief="flat", highlightthickness=0, activestyle="none")
        horizontal = ttk.Scrollbar(left, orient="horizontal", command=self.list.xview)
        self.list.configure(xscrollcommand=horizontal.set)
        horizontal.pack(side="bottom", fill="x")
        scroll = ttk.Scrollbar(left, command=self.list.yview)
        self.list.config(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.list.pack(fill="both", expand=True)
        pane.add(left, weight=1)
        right = ttk.Frame(pane, padding=(8,4,8,8), style="Card.TFrame")
        self.preview_title = tk.StringVar(value="Original image")
        ttk.Label(right, textvariable=self.preview_title, style="CardHeading.TLabel").pack(anchor="w", pady=8)
        tools = ttk.Frame(right)
        tools.pack(side="bottom", fill="x", pady=(8,0))
        for column in range(5):
            tools.columnconfigure(column, weight=1)
        for col, (label, cmd) in enumerate([("Prev", lambda: self.navigate(-1)), ("Next", lambda: self.navigate(1)), ("-", lambda: self.adjust_zoom(.8)), ("Fit", lambda: self.adjust_zoom(0)), ("+", lambda: self.adjust_zoom(1.25))]):
            ttk.Button(tools, text=label, command=cmd, style="Compact.TButton").grid(row=0, column=col, sticky="ew", padx=2)
        self.canvas = tk.Canvas(right, bg=theme.FIELD, highlightthickness=0, width=220, height=200)
        vs = ttk.Scrollbar(right, orient="vertical", command=self.canvas.yview)
        hs = ttk.Scrollbar(right, orient="horizontal", command=self.canvas.xview)
        self.canvas.configure(yscrollcommand=vs.set, xscrollcommand=hs.set)
        hs.pack(side="bottom", fill="x")
        vs.pack(side="right", fill="y")
        self.canvas.pack(fill="both", expand=True)
        self.canvas.create_text(150,100,text="Select an image",fill=theme.MUTED)
        self.canvas.bind("<Configure>", self.resize_preview)
        output = ttk.Frame(pane, padding=(8,4,8,8), style="Card.TFrame")
        ttk.Label(output, text="Translation results", style="CardHeading.TLabel").pack(anchor="w", pady=8)
        tabs = ttk.Notebook(output)
        tabs.pack(fill="both", expand=True)
        english = ttk.Frame(tabs, padding=6)
        original = ttk.Frame(tabs, padding=6)
        tabs.add(english, text="English translation")
        tabs.add(original, text="Original / notes")
        self.translation = self.textbox(english, "English translation")
        self.original = self.textbox(original, "Original transcription / notes")
        pane.add(right, weight=3)
        pane.add(output, weight=3)
        self.root.after_idle(lambda: self.position_panes(pane))
        self.list.bind("<<ListboxSelect>>", self.show)
        footer = ttk.Frame(workspace, padding=(8,8))
        footer.pack(side="bottom", fill="x", before=pane)
        ttk.Label(footer, text="Processing queue", style="Heading.TLabel").pack(anchor="w")
        self.progress = ttk.Progressbar(footer)
        self.progress.pack(fill="x", pady=8)
        self.metrics = tk.StringVar(value="Ready")
        ttk.Label(footer, textvariable=self.metrics, style="Muted.TLabel").pack(anchor="w")
        ttk.Label(footer, textvariable=self.status, wraplength=950).pack(anchor="w", pady=4)
        root.after(1000, self.tick)
        root.after(100, self.poll)
        root.after(1500, self.check_updates)
        root.after(2200, self.repair_shortcuts)
        root.protocol("WM_DELETE_WINDOW", self.close)

    def repair_shortcuts(self):
        def worker():
            try:
                shortcuts.repair()
            except Exception as exc:
                self.events.put(("shortcut_error", str(exc)))
        threading.Thread(target=worker, daemon=True).start()

    def position_panes(self, pane):
        width=pane.winfo_width()
        if width > 600:
            pane.sashpos(0, int(width*.22))
            pane.sashpos(1, int(width*.60))

    def check_updates(self):
        if self.update_busy:
            return
        if self.latest_update:
            self.install_update()
            return
        self.update_busy = True
        self.update_button.configure(state="disabled")
        self.update_status.set("Checking GitHub for updates...")
        def worker():
            try:
                current, latest = updater.check()
                self.events.put(("update_check", current, latest))
            except Exception as exc:
                self.events.put(("update_error", str(exc)))
        threading.Thread(target=worker, daemon=True).start()

    def install_update(self):
        if self.busy:
            messagebox.showinfo("Update", "Finish or cancel the translation batch first.")
            return
        if not messagebox.askyesno("Install update", "Install the available update and restart Lens? Export any results you want to keep first. The current queue and unsaved results will be lost."):
            return
        expected = self.latest_update
        self.update_busy = True
        self.update_button.configure(state="disabled")
        for b in self.buttons:
            b.configure(state="disabled")
        self.combo.configure(state="disabled")
        self.model_combo.configure(state="disabled")
        self.update_status.set("Installing update...")
        def worker():
            try:
                updater.apply(expected)
                self.events.put(("update_installed",))
            except Exception as exc:
                self.events.put(("update_error", str(exc)))
        threading.Thread(target=worker, daemon=True).start()

    def textbox(self, parent, title):
        header=ttk.Frame(parent)
        header.pack(fill="x", pady=(0,6))
        ttk.Label(header, text=title, style="Muted.TLabel").pack(side="left")
        frame = ttk.Frame(parent)
        frame.pack(fill="both", expand=True)
        widget = tk.Text(frame, wrap="word", font=("Segoe UI", 12), width=24, height=8, bg=theme.FIELD, fg=theme.TEXT, insertbackground=theme.TEXT, selectbackground="#176183", relief="flat", highlightthickness=0, padx=12, pady=10)
        ttk.Button(header, text="Copy", style="Compact.TButton", command=lambda: self.copy_text(widget)).pack(side="right")
        scroll = ttk.Scrollbar(frame, command=widget.yview)
        widget.config(yscrollcommand=scroll.set, state="disabled")
        scroll.pack(side="right", fill="y")
        widget.pack(fill="both", expand=True)
        return widget

    def add(self):
        self.append(filedialog.askopenfilenames(filetypes=[("Images", "*.png *.jpg *.jpeg *.bmp *.tif *.tiff *.webp")]))
    def folder(self):
        folder = filedialog.askdirectory()
        if folder:
            self.append(sorted(Path(folder).iterdir()))
    def append(self, paths):
        known = set(self.paths)
        for p in collect(paths):
            if p not in known:
                self.paths.append(p)
                known.add(p)
                self.list.insert("end", p.name)
        self.queue_title.set(f"Images ({len(self.paths)})")
        self.status.set(f"{len(self.paths)} images queued. No fixed batch count limit.")
        self.tick_metrics()
        if self.paths and not self.list.curselection():
            self.list.selection_set(0)
            self.show()
    def clear(self):
        self.paths.clear()
        self.queue_title.set("Images (0)")
        self.results.clear()
        self.list.delete(0, "end")
        self.show()
        self.status.set("Queue cleared.")
        self.progress.configure(value=0)
        self.tick_metrics()
    def change_language(self, event=None):
        self.results.clear()
        for i, p in enumerate(self.paths):
            self.list.delete(i)
            self.list.insert(i, p.name)
        self.show()
        self.tick_metrics()
    def launch(self, download):
        if self.busy or self.update_busy:
            return
        lang = self.language.get()
        model = self.model.get()
        pending = [] if download else [(i,p) for i,p in enumerate(self.paths) if not self.results.get(p, {}).get("translation")]
        if not download and not pending:
            self.status.set("No pending images.")
            return
        self.busy = True
        self.stop.clear()
        self.started_at = time.monotonic()
        self.log.clear()
        for b in self.buttons:
            b.configure(state="disabled")
        self.combo.configure(state="disabled")
        self.model_combo.configure(state="disabled")
        self.cancel.configure(state="normal")
        self.progress.configure(maximum=max(1,len(pending)), value=0)
        self.status.set("Preparing local vision model...")
        def worker():
            try:
                if download:
                    raise RuntimeError("Install models through the Vision setup script.")
                ensure_engine(model)
                for i,p in pending:
                    if self.stop.is_set():
                        break
                    def operation(attempt):
                        if attempt > 1:
                            ensure_engine(model)
                        return translate_vision(p, model, lang, attempt=attempt, stop=self.stop)
                    def notify(attempt, maximum, error):
                        self.events.put(("attempt", p.name, attempt, maximum, error))
                    result = translate_with_retry(operation, self.stop, notify)
                    if result is None:
                        break
                    self.events.put(("result", i, p, result))
                self.events.put(("done", "Cancelled; completed results retained." if self.stop.is_set() else "Finished. Language ready." if download else "Batch finished. Failed images can be retried."))
            except Exception as exc:
                self.events.put(("done", str(exc)))
        threading.Thread(target=worker, daemon=True).start()
    def run(self):
        self.launch(False)
    def download(self):
        self.launch(True)
    def poll(self):
        try:
            for _ in range(32):
                event = self.events.get_nowait()
                if event[0] == "shortcut_error":
                    self.log.append("Shortcut repair: " + event[1])
                elif event[0] == "update_check":
                    _, current, latest = event
                    self.update_busy = False
                    self.latest_update = latest if current != latest else None
                    self.update_button.configure(state="normal", text="Install update" if self.latest_update else "Check for updates")
                    self.update_status.set(f"Update available: {latest[:8]}" if self.latest_update else f"Up to date | {current[:8]}")
                elif event[0] == "update_error":
                    self.update_busy = False
                    self.latest_update = None
                    self.update_button.configure(state="normal", text="Check for updates")
                    self.update_status.set("Update unavailable")
                    if not self.busy:
                        for b in self.buttons:
                            b.configure(state="normal")
                        self.combo.configure(state="readonly")
                        self.model_combo.configure(state="readonly")
                    messagebox.showwarning("Update", event[1])
                elif event[0] == "update_installed":
                    try:
                        env = os.environ.copy()
                        env["LENS_MODEL"] = self.model.get()
                        launcher = Path(sys.executable).with_name("pythonw.exe") if sys.platform == "win32" else Path(sys.executable)
                        subprocess.Popen([str(launcher if launcher.is_file() else sys.executable), str(Path(__file__).resolve())], cwd=str(updater.ROOT), env=env)
                    except OSError as exc:
                        self.update_busy = False
                        self.update_status.set("Update installed. Close and reopen Lens.")
                        messagebox.showwarning("Restart", str(exc))
                    else:
                        self.root.destroy()
                        return
                elif event[0] == "attempt":
                    _, name, attempt, maximum, error = event
                    self.status.set(f"{name} | Attempt {attempt}/{maximum}" + (f" | Previous error: {error}" if error else ""))
                    self.log.append(self.status.get())
                elif event[0] == "result":
                    _, i,p,r = event
                    self.results[p] = r
                    selected = self.list.curselection()
                    self.list.delete(i)
                    self.list.insert(i, ("[Failed] " if "error" in r else "[Review] " if r.get("uncertain") else "[Generated] ") + p.name)
                    if selected:
                        self.list.selection_set(selected[0])
                    self.progress.configure(value=float(self.progress["value"]) + 1)
                    self.status.set(f"Processed: {p.name}")
                    self.log.append(f"{p.name}: {r.get('error', 'Generated')} ({r.get('attempts', 1)} attempts)")
                    self.list.itemconfig(i, fg="#ff9292" if "error" in r else "#efc479" if r.get("uncertain") else theme.TEAL)
                    self.show()
                else:
                    self.busy = False
                    self.tick_metrics()
                    self.started_at = None
                    success = sum("translation" in r for r in self.results.values())
                    failed = sum("error" in r for r in self.results.values())
                    self.status.set(f"{event[1]} | {success} generated (not verified), {failed} failed, {len(self.paths)-success-failed} pending.")
                    if self.paths and not self.list.curselection():
                        index = next((i for i,p in enumerate(self.paths) if "error" in self.results.get(p, {})), 0)
                        self.list.selection_set(index)
                        self.list.see(index)
                        self.show()
                    for b in self.buttons:
                        b.configure(state="normal")
                    self.combo.configure(state="readonly")
                    self.model_combo.configure(state="readonly")
                    self.cancel.configure(state="disabled")
        except queue.Empty:
            pass
        self.root.after(100, self.poll)
    def show(self, event=None):
        selection = self.list.curselection()
        result = self.results.get(self.paths[selection[0]], {}) if selection else {}
        if selection and "error" in result:
            self.status.set(f"{self.paths[selection[0]].name}: {result['error']}")
        path = self.paths[selection[0]] if selection else None
        if path != self.preview_path:
            self.preview_path = path
            self.zoom = 1.0
            self.canvas.xview_moveto(0)
            self.canvas.yview_moveto(0)
            self.render_preview()
        self.preview_title.set(f"Original image  |  {selection[0]+1}/{len(self.paths)}" if path else "Original image")
        original = result.get("original","")
        if result.get("notes") or result.get("uncertain"):
            original += "\n\nReview notes: " + result.get("notes","Uncertain reading")
        for box, value in [(self.original,original), (self.translation,result.get("translation",result.get("error","")))]:
            box.configure(state="normal")
            box.delete("1.0","end")
            box.insert("1.0",value)
            box.configure(state="disabled")
    def navigate(self, delta):
        if not self.paths:
            return
        selection=self.list.curselection()
        index=max(0,min(len(self.paths)-1,(selection[0] if selection else 0)+delta))
        self.list.selection_clear(0,"end")
        self.list.selection_set(index)
        self.list.see(index)
        self.show()

    def resize_preview(self, event=None):
        if getattr(self,"resize_job",None):
            self.root.after_cancel(self.resize_job)
        self.resize_job=self.root.after(150,self.render_preview)

    def adjust_zoom(self, factor):
        self.zoom=max(.25,min(4,self.zoom*factor)) if factor else 1.0
        self.render_preview()

    def render_preview(self):
        if getattr(self,"resize_job",None):
            self.root.after_cancel(self.resize_job)
        self.resize_job=None
        self.canvas.delete("all")
        self.canvas.configure(scrollregion=(0,0,0,0))
        self.preview_photo=None
        try:
            if not self.preview_path:
                self.canvas.create_text(max(50,self.canvas.winfo_width()/2),max(50,self.canvas.winfo_height()/2),text="Add or select an image",fill=theme.MUTED,font=("Segoe UI",12))
                return
            with Image.open(self.preview_path) as source:
                if source.width*source.height > 40_000_000:
                    raise ValueError("Image too large")
                image=ImageOps.exif_transpose(source).convert("RGB")
                width,height=image.size
                scale=min(max(100,self.canvas.winfo_width()-12)/width,max(100,self.canvas.winfo_height()-12)/height)*self.zoom
                scale=min(scale, 4096/max(width,height))
                image=image.resize((max(1,int(width*scale)),max(1,int(height*scale))),Image.Resampling.LANCZOS)
                self.preview_photo=ImageTk.PhotoImage(image)
                self.canvas.create_image(max(0,(self.canvas.winfo_width()-image.width)//2),0,image=self.preview_photo,anchor="nw")
                self.canvas.configure(scrollregion=(0,0,max(image.width,self.canvas.winfo_width()),image.height))
        except Exception as exc:
            self.canvas.create_text(10,20,text=f"Preview unavailable: {exc}",anchor="nw",fill=theme.TEXT,width=250)

    def copy_text(self, widget):
        self.root.clipboard_clear()
        self.root.clipboard_append(widget.get("1.0","end-1c"))

    def tick_metrics(self):
        total=len(self.paths)
        generated=sum("translation" in r for r in self.results.values())
        failed=sum("error" in r for r in self.results.values())
        elapsed=int(time.monotonic()-self.started_at) if self.started_at is not None else 0
        self.metrics.set(f"{generated} generated  |  {failed} failed  |  {total-generated-failed} pending  |  {elapsed}s elapsed")

    def tick(self):
        if self.started_at is not None:
            self.tick_metrics()
        self.root.after(1000,self.tick)

    def engine_info(self):
        messagebox.showinfo("AI engine",f"Selected model: {self.model.get()}\nLocal Ollama endpoint: 127.0.0.1:11434\nEngine readiness is checked before translation.")

    def settings(self):
        messagebox.showinfo("Settings",f"Source: {self.language.get()}\nModel: {self.model.get()}\nUpdates: {self.update_status.get()}\nUse the toolbar to change model or install an update.")

    def show_log(self):
        window=tk.Toplevel(self.root)
        window.title("Processing log")
        window.geometry("760x480")
        widget=tk.Text(window,bg=theme.FIELD,fg=theme.TEXT,wrap="word")
        widget.pack(fill="both",expand=True)
        widget.insert("1.0","\n".join(self.log) or "No processing events yet.")
        widget.configure(state="disabled")

    def export(self):
        if not self.results:
            return
        filename = filedialog.asksaveasfilename(defaultextension=".json", filetypes=[("JSON","*.json")])
        if filename:
            try:
                with open(filename,"w",encoding="utf-8") as f:
                    json.dump([{"file":str(p), "language":self.language.get(), **r} for p,r in self.results.items()], f, ensure_ascii=False, indent=2)
            except OSError as exc:
                messagebox.showerror("Export failed",str(exc))
    def close(self):
        if self.update_busy:
            messagebox.showinfo("Update", "Wait for the update operation to finish before closing.")
            return
        if not self.busy or messagebox.askyesno("Exit","Stop processing and exit? Unsaved results will be lost."):
            self.stop.set()
            self.root.destroy()

if __name__ == "__main__":
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("unknownleaves.LensDesktop")
        except (AttributeError, OSError):
            pass
    root = tk.Tk()
    App(root)
    root.mainloop()
