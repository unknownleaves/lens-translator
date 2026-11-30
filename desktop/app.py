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

class App:
    def __init__(self, root):
        self.root = root
        root.title("Lens Desktop | Offline translator")
        root.geometry("1450x850")
        self.paths = []
        self.results = {}
        self.events = queue.Queue(maxsize=64)
        self.stop = threading.Event()
        self.busy = False
        self.update_busy = False
        self.latest_update = None
        self.update_status = tk.StringVar(value="Checking for updates...")
        self.language = tk.StringVar(value="Auto detect")
        preferred = os.environ.get("LENS_MODEL", MODELS[0])
        available = installed_models()
        if available and preferred not in available:
            preferred = available[0]
        self.model = tk.StringVar(value=preferred)
        self.preview_path = None
        self.preview_photo = None
        self.status = tk.StringVar(value="Add images and select their source language.")
        bar = ttk.Frame(root, padding=12)
        bar.pack(fill="x")
        ttk.Label(bar, text="LENS  /  Offline translator", font=("Segoe UI", 18, "bold")).pack(anchor="w")
        controls = ttk.Frame(bar)
        controls.pack(fill="x", pady=10)
        self.buttons = []
        for label, cmd in [("Add images", self.add), ("Add folder", self.folder), ("Clear", self.clear), ("Translate pending", self.run), ("Export JSON", self.export)]:
            b = ttk.Button(controls, text=label, command=cmd)
            b.pack(side="left", padx=3)
            self.buttons.append(b)
        self.cancel = ttk.Button(controls, text="Cancel", command=self.stop.set, state="disabled")
        self.cancel.pack(side="left")
        self.update_button = ttk.Button(controls, text="Check for updates", command=self.check_updates)
        self.update_button.pack(side="right", padx=3)
        ttk.Label(bar, textvariable=self.update_status).pack(anchor="e")
        self.combo = ttk.Combobox(bar, textvariable=self.language, values=["Auto detect", "Korean", "Japanese", "Chinese", "Spanish", "French", "German", "Arabic", "Hebrew", "Russian", "English"], state="readonly")
        self.combo.pack(anchor="w")
        self.combo.bind("<<ComboboxSelected>>", self.change_language)
        self.model_combo = ttk.Combobox(bar, textvariable=self.model, values=MODELS, state="readonly", width=28)
        self.model_combo.pack(anchor="w", pady=3)
        self.model_combo.bind("<<ComboboxSelected>>", self.change_language)
        pane = ttk.Panedwindow(root, orient="horizontal")
        pane.pack(fill="both", expand=True, padx=12)
        left = ttk.Frame(pane)
        self.list = tk.Listbox(left, exportselection=False, width=28)
        horizontal = ttk.Scrollbar(left, orient="horizontal", command=self.list.xview)
        self.list.configure(xscrollcommand=horizontal.set)
        horizontal.pack(side="bottom", fill="x")
        scroll = ttk.Scrollbar(left, command=self.list.yview)
        self.list.config(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.list.pack(fill="both", expand=True)
        pane.add(left, weight=1)
        right = ttk.Frame(pane)
        self.preview = ttk.Label(right, text="Select an image to preview", anchor="center")
        self.preview.pack(fill="both", expand=True)
        output = ttk.Frame(pane)
        self.translation = self.textbox(output, "English translation")
        self.original = self.textbox(output, "Original transcription / notes")
        pane.add(right, weight=3)
        pane.add(output, weight=3)
        self.list.bind("<<ListboxSelect>>", self.show)
        self.progress = ttk.Progressbar(root)
        self.progress.pack(fill="x", padx=12, pady=8)
        ttk.Label(root, textvariable=self.status, wraplength=1000).pack(anchor="w", padx=12, pady=5)
        root.after(100, self.poll)
        root.after(1500, self.check_updates)
        root.protocol("WM_DELETE_WINDOW", self.close)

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
        ttk.Label(parent, text=title, font=("Segoe UI", 11, "bold")).pack(anchor="w")
        frame = ttk.Frame(parent)
        frame.pack(fill="both", expand=True)
        widget = tk.Text(frame, wrap="word", font=("Segoe UI", 12), height=8)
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
        self.status.set(f"{len(self.paths)} images queued. No fixed batch count limit.")
        if self.paths and not self.list.curselection():
            self.list.selection_set(0)
            self.show()
    def clear(self):
        self.paths.clear()
        self.results.clear()
        self.list.delete(0, "end")
        self.show()
        self.status.set("Queue cleared.")
    def change_language(self, event=None):
        self.results.clear()
        for i, p in enumerate(self.paths):
            self.list.delete(i)
            self.list.insert(i, p.name)
        self.show()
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
                if event[0] == "update_check":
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
                        subprocess.Popen([sys.executable, str(Path(__file__).resolve())], cwd=str(updater.ROOT), env=env)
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
                    self.show()
                else:
                    self.busy = False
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
            self.preview_photo = None
            try:
                if path:
                    with Image.open(path) as source:
                        if source.width * source.height > 40_000_000:
                            raise ValueError("Image too large")
                        image = ImageOps.exif_transpose(source).convert("RGB")
                        image.thumbnail((480, 620), Image.Resampling.LANCZOS)
                        self.preview_photo = ImageTk.PhotoImage(image)
                self.preview.configure(image=self.preview_photo or "", text="" if path else "Select an image")
            except Exception as exc:
                self.preview.configure(image="", text=f"Preview unavailable: {exc}")
        original = result.get("original","")
        if result.get("notes") or result.get("uncertain"):
            original += "\n\nReview notes: " + result.get("notes","Uncertain reading")
        for box, value in [(self.original,original), (self.translation,result.get("translation",result.get("error","")))]:
            box.configure(state="normal")
            box.delete("1.0","end")
            box.insert("1.0",value)
            box.configure(state="disabled")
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
    root = tk.Tk()
    App(root)
    root.mainloop()
