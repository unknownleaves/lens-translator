import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
import threading
import queue
import json
from engine import LANGUAGES, collect, prepare_language, translate_image

class App:
    def __init__(self, root):
        self.root = root
        root.title("Lens Desktop | Offline translator")
        root.geometry("1100x720")
        self.paths = []
        self.results = {}
        self.events = queue.Queue(maxsize=64)
        self.stop = threading.Event()
        self.busy = False
        self.language = tk.StringVar(value="Spanish")
        self.status = tk.StringVar(value="Add images and select their source language.")
        bar = ttk.Frame(root, padding=12)
        bar.pack(fill="x")
        ttk.Label(bar, text="LENS  /  Offline translator", font=("Segoe UI", 18, "bold")).pack(anchor="w")
        controls = ttk.Frame(bar)
        controls.pack(fill="x", pady=10)
        self.buttons = []
        for label, cmd in [("Add images", self.add), ("Add folder", self.folder), ("Clear", self.clear), ("Download language pack", self.download), ("Translate pending", self.run), ("Export JSON", self.export)]:
            b = ttk.Button(controls, text=label, command=cmd)
            b.pack(side="left", padx=3)
            self.buttons.append(b)
        self.cancel = ttk.Button(controls, text="Cancel", command=self.stop.set, state="disabled")
        self.cancel.pack(side="left")
        self.combo = ttk.Combobox(bar, textvariable=self.language, values=list(LANGUAGES), state="readonly")
        self.combo.pack(anchor="w")
        self.combo.bind("<<ComboboxSelected>>", self.change_language)
        pane = ttk.Panedwindow(root, orient="horizontal")
        pane.pack(fill="both", expand=True, padx=12)
        left = ttk.Frame(pane)
        self.list = tk.Listbox(left, exportselection=False, width=42)
        horizontal = ttk.Scrollbar(left, orient="horizontal", command=self.list.xview)
        self.list.configure(xscrollcommand=horizontal.set)
        horizontal.pack(side="bottom", fill="x")
        scroll = ttk.Scrollbar(left, command=self.list.yview)
        self.list.config(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.list.pack(fill="both", expand=True)
        pane.add(left, weight=1)
        right = ttk.Frame(pane)
        self.original = self.textbox(right, "Original text")
        self.translation = self.textbox(right, "English translation")
        pane.add(right, weight=3)
        self.list.bind("<<ListboxSelect>>", self.show)
        self.progress = ttk.Progressbar(root)
        self.progress.pack(fill="x", padx=12, pady=8)
        ttk.Label(root, textvariable=self.status, wraplength=1000).pack(anchor="w", padx=12, pady=5)
        root.after(100, self.poll)
        root.protocol("WM_DELETE_WINDOW", self.close)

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
        if self.busy:
            return
        lang = self.language.get()
        pending = [] if download else [(i,p) for i,p in enumerate(self.paths) if not self.results.get(p, {}).get("translation")]
        if not download and not pending:
            self.status.set("No pending images.")
            return
        self.busy = True
        self.stop.clear()
        for b in self.buttons:
            b.configure(state="disabled")
        self.combo.configure(state="disabled")
        self.cancel.configure(state="normal")
        self.progress.configure(maximum=max(1,len(pending)), value=0)
        self.status.set("Preparing local language engine...")
        def worker():
            try:
                ocr, translate = prepare_language(lang, download)
                for i,p in pending:
                    if self.stop.is_set():
                        break
                    try:
                        original, english = translate_image(p, ocr, translate)
                        result = {"original": original, "translation": english}
                    except Exception as exc:
                        result = {"error": str(exc)}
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
                if event[0] == "result":
                    _, i,p,r = event
                    self.results[p] = r
                    selected = self.list.curselection()
                    self.list.delete(i)
                    self.list.insert(i, ("[Failed] " if "error" in r else "[Done] ") + p.name)
                    if selected:
                        self.list.selection_set(selected[0])
                    self.progress.configure(value=float(self.progress["value"]) + 1)
                    self.status.set(f"Processed: {p.name}")
                    self.show()
                else:
                    self.busy = False
                    success = sum("translation" in r for r in self.results.values())
                    failed = sum("error" in r for r in self.results.values())
                    self.status.set(f"{event[1]} | {success} successful, {failed} failed, {len(self.paths)-success-failed} pending.")
                    if self.paths and not self.list.curselection():
                        index = next((i for i,p in enumerate(self.paths) if "error" in self.results.get(p, {})), 0)
                        self.list.selection_set(index)
                        self.list.see(index)
                        self.show()
                    for b in self.buttons:
                        b.configure(state="normal")
                    self.combo.configure(state="readonly")
                    self.cancel.configure(state="disabled")
        except queue.Empty:
            pass
        self.root.after(100, self.poll)
    def show(self, event=None):
        selection = self.list.curselection()
        result = self.results.get(self.paths[selection[0]], {}) if selection else {}
        if selection and "error" in result:
            self.status.set(f"{self.paths[selection[0]].name}: {result['error']}")
        for box, value in [(self.original,result.get("original","")), (self.translation,result.get("translation",result.get("error","")))]:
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
        if not self.busy or messagebox.askyesno("Exit","Stop processing and exit? Unsaved results will be lost."):
            self.stop.set()
            self.root.destroy()

if __name__ == "__main__":
    root = tk.Tk()
    App(root)
    root.mainloop()
