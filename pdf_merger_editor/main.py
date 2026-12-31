"""PDF Merger & Editor v0.2: file drop, ordering, metadata and page preview."""
import os
import tempfile
from datetime import datetime
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from pypdf import PdfReader, PdfWriter
from tkinterdnd2 import DND_FILES, TkinterDnD
import pymupdf
from PIL import Image, ImageTk


def readable_size(n):
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.1f} {unit}"
        n /= 1024


class App:
    def __init__(self, root):
        self.root = root
        self.files = []
        self.current_page = 0
        self.preview_image = None
        self.drag_start = None
        self.sort_key = None
        self.sort_reverse = False
        root.title("PDF Merger & Editor | v0.2")
        root.geometry("1150x690")
        root.minsize(850, 540)
        self.status = tk.StringVar(value="Drop PDFs into the list, or use Add PDFs / Add Folder.")
        self.page_text = tk.StringVar(value="No preview")

        toolbar = ttk.Frame(root, padding=10)
        toolbar.pack(fill="x")
        for label, callback in (("Add PDFs", self.add_files), ("Add Folder", self.add_folder),
                                ("Move Up", lambda: self.move(-1)), ("Move Down", lambda: self.move(1)),
                                ("Remove", self.remove), ("Clear", self.clear),
                                ("Merge & Save", self.merge)):
            ttk.Button(toolbar, text=label, command=callback).pack(side="left", padx=3)

        pane = ttk.Panedwindow(root, orient="horizontal")
        pane.pack(fill="both", expand=True, padx=10, pady=5)
        left = ttk.Frame(pane)
        right = ttk.Frame(pane, padding=8)
        pane.add(left, weight=3)
        pane.add(right, weight=2)
        ttk.Label(left, text="Merge sequence (drag rows to reorder; drop files here)").pack(anchor="w", pady=(0, 5))
        cols = ("order", "name", "pages", "size", "modified", "folder")
        self.tree = ttk.Treeview(left, columns=cols, show="headings", selectmode="browse")
        headings = {"order": "#", "name": "File name", "pages": "Pages", "size": "Size",
                    "modified": "Modified", "folder": "Folder"}
        widths = {"order": 42, "name": 230, "pages": 65, "size": 85, "modified": 140, "folder": 230}
        for col in cols:
            self.tree.heading(col, text=headings[col], command=lambda c=col: self.sort_column(c))
            self.tree.column(col, width=widths[col], minwidth=35, stretch=(col in ("name", "folder")))
        self.tree.column("order", anchor="center", stretch=False)
        self.tree.column("pages", anchor="center", stretch=False)
        self.tree.column("size", anchor="e", stretch=False)
        scrollbar = ttk.Scrollbar(left, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        self.tree.bind("<<TreeviewSelect>>", self.selection_changed)
        self.tree.bind("<ButtonPress-1>", self.start_drag)
        self.tree.bind("<ButtonRelease-1>", self.end_drag)
        self.tree.drop_target_register(DND_FILES)
        self.tree.dnd_bind("<<Drop>>", self.drop_files)

        ttk.Label(right, text="PDF page preview", font=("Segoe UI", 12, "bold")).pack(anchor="w")
        self.preview = ttk.Label(right, text="Select a PDF to preview", anchor="center")
        self.preview.pack(fill="both", expand=True, pady=8)
        nav = ttk.Frame(right)
        nav.pack(fill="x")
        ttk.Button(nav, text="◀ Previous", command=lambda: self.change_page(-1)).pack(side="left")
        ttk.Label(nav, textvariable=self.page_text).pack(side="left", expand=True)
        ttk.Button(nav, text="Next ▶", command=lambda: self.change_page(1)).pack(side="right")
        ttk.Button(right, text="Open selected PDF in default viewer", command=self.open_selected).pack(fill="x", pady=8)
        ttk.Label(root, textvariable=self.status, padding=(10, 5)).pack(fill="x")
        self.root.bind("<Configure>", self.on_resize)
        self.resize_job = None

    def selected_index(self):
        selected = self.tree.selection()
        return int(selected[0]) if selected else None

    def refresh(self, select=None):
        self.tree.delete(*self.tree.get_children())
        for i, item in enumerate(self.files):
            self.tree.insert("", "end", iid=str(i), values=(i + 1, item["path"].name,
                item["pages"], readable_size(item["size"]),
                datetime.fromtimestamp(item["mtime"]).strftime("%Y-%m-%d %H:%M"),
                str(item["path"].parent)))
        if select is not None and 0 <= select < len(self.files):
            self.tree.selection_set(str(select))
            self.tree.see(str(select))
        self.status.set(f"{len(self.files)} PDFs | {sum(x['pages'] for x in self.files)} pages | Merge follows the numbered order.")
        self.selection_changed()

    def add_paths(self, paths):
        existing = {str(item["path"]).casefold() for item in self.files}
        errors = []
        count = 0
        for raw in paths:
            path = Path(raw).expanduser()
            if path.is_dir():
                # Folder imports use filename order, not modification date.
                candidates = sorted((p for p in path.iterdir() if p.is_file() and p.suffix.lower() == ".pdf"),
                                    key=lambda p: p.name.casefold())
            else:
                candidates = [path]
            for p in candidates:
                if p.suffix.lower() != ".pdf" or not p.is_file():
                    continue
                p = p.resolve()
                key = str(p).casefold()
                if key in existing:
                    continue
                try:
                    reader = PdfReader(str(p))
                    if reader.is_encrypted:
                        raise ValueError("Password-protected PDF")
                    pages = len(reader.pages)
                    stat = p.stat()
                    self.files.append({"path": p, "pages": pages, "size": stat.st_size, "mtime": stat.st_mtime})
                    existing.add(key)
                    count += 1
                except Exception as exc:
                    errors.append(f"{p.name}: {exc}")
        self.refresh(len(self.files) - 1 if count else self.selected_index())
        if errors:
            messagebox.showwarning("Some files skipped", "\n".join(errors[:8]))

    def add_files(self):
        paths = filedialog.askopenfilenames(title="Add PDFs", filetypes=[("PDF files", "*.pdf")])
        self.add_paths(paths)

    def add_folder(self):
        folder = filedialog.askdirectory(title="Add PDFs from folder")
        if folder:
            self.add_paths([folder])

    def drop_files(self, event):
        self.add_paths(self.root.tk.splitlist(event.data))

    def move(self, direction):
        i = self.selected_index()
        if i is None or not (0 <= i + direction < len(self.files)):
            return
        j = i + direction
        self.files[i], self.files[j] = self.files[j], self.files[i]
        self.refresh(j)

    def remove(self):
        i = self.selected_index()
        if i is not None:
            self.files.pop(i)
            self.refresh(min(i, len(self.files) - 1))

    def clear(self):
        if self.files and messagebox.askyesno("Clear list", "Remove all PDFs from the merge list?"):
            self.files.clear()
            self.refresh()

    def start_drag(self, event):
        row = self.tree.identify_row(event.y)
        self.drag_start = int(row) if row else None

    def end_drag(self, event):
        if self.drag_start is None:
            return
        row = self.tree.identify_row(event.y)
        if row:
            dest = int(row)
            source = self.drag_start
            if source != dest and 0 <= source < len(self.files):
                item = self.files.pop(source)
                self.files.insert(dest, item)
                self.refresh(dest)
        self.drag_start = None

    def sort_column(self, column):
        if column == "order":
            return
        key_map = {"name": lambda x: x["path"].name.casefold(), "pages": lambda x: x["pages"],
                   "size": lambda x: x["size"], "modified": lambda x: x["mtime"],
                   "folder": lambda x: str(x["path"].parent).casefold()}
        self.sort_reverse = not self.sort_reverse if self.sort_key == column else False
        self.sort_key = column
        self.files.sort(key=key_map[column], reverse=self.sort_reverse)
        self.refresh(0 if self.files else None)

    def selection_changed(self, event=None):
        self.current_page = 0
        self.render_preview()

    def change_page(self, delta):
        i = self.selected_index()
        if i is not None:
            self.current_page = max(0, min(self.files[i]["pages"] - 1, self.current_page + delta))
            self.render_preview()

    def on_resize(self, event):
        if event.widget is self.root:
            if self.resize_job:
                self.root.after_cancel(self.resize_job)
            self.resize_job = self.root.after(250, self.render_preview)

    def render_preview(self):
        i = self.selected_index()
        if i is None:
            self.preview.configure(image="", text="Select a PDF to preview")
            self.preview_image = None
            self.page_text.set("No preview")
            return
        item = self.files[i]
        self.page_text.set(f"Page {self.current_page + 1} of {item['pages']}")
        try:
            with pymupdf.open(str(item["path"])) as doc:
                page = doc[self.current_page]
                available_w = max(self.preview.winfo_width() - 20, 300)
                available_h = max(self.preview.winfo_height() - 20, 350)
                zoom = min(available_w / page.rect.width, available_h / page.rect.height, 1.7)
                pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False)
                image = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
            self.preview_image = ImageTk.PhotoImage(image)
            self.preview.configure(image=self.preview_image, text="")
        except Exception as exc:
            self.preview.configure(image="", text=f"Preview unavailable:\n{exc}")
            self.preview_image = None

    def open_selected(self):
        i = self.selected_index()
        if i is not None:
            try:
                os.startfile(str(self.files[i]["path"]))
            except Exception as exc:
                messagebox.showerror("Cannot open PDF", str(exc))

    def merge(self):
        if len(self.files) < 2:
            messagebox.showwarning("Add files", "Please add at least two PDFs.")
            return
        destination = filedialog.asksaveasfilename(defaultextension=".pdf", filetypes=[("PDF files", "*.pdf")],
                                                   title="Save merged PDF")
        if not destination:
            return
        dest = Path(destination).resolve()
        if any(dest == x["path"] for x in self.files):
            messagebox.showerror("Unsafe output", "The output must not overwrite an input PDF.")
            return
        writer = PdfWriter()
        temporary = None
        try:
            for item in self.files:
                writer.append(str(item["path"]), import_outline=False)
            # Write to a temporary file first, then replace the destination on success.
            with tempfile.NamedTemporaryFile(prefix="pdf_merge_", suffix=".pdf", dir=dest.parent,
                                             delete=False) as stream:
                temporary = Path(stream.name)
                writer.write(stream)
            if dest.exists() and not messagebox.askyesno("Replace file?", f"Replace existing output?\n{dest}"):
                temporary.unlink(missing_ok=True)
                return
            os.replace(temporary, dest)
            messagebox.showinfo("Merge complete", f"Saved {sum(x['pages'] for x in self.files)} pages to:\n{dest}")
        except Exception as exc:
            messagebox.showerror("Merge failed", str(exc))
            if temporary:
                temporary.unlink(missing_ok=True)
        finally:
            writer.close()


if __name__ == "__main__":
    root = TkinterDnD.Tk()
    app = App(root)
    root.mainloop()
