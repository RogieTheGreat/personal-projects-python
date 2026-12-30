import tkinter as tk
from tkinter import filedialog, messagebox
from pathlib import Path
from pypdf import PdfReader, PdfWriter


class PDFMergerApp:
    def __init__(self, root):
        self.root = root
        self.root.title("PDF Merger & Editor")
        self.root.geometry("850x550")

        self.files = []

        title = tk.Label(
            root,
            text="PDF Merger & Editor",
            font=("Arial", 20, "bold")
        )
        title.pack(pady=20)

        self.listbox = tk.Listbox(
            root,
            width=100,
            height=15,
            selectmode=tk.SINGLE
        )
        self.listbox.pack(padx=20, pady=10)

        button_frame = tk.Frame(root)
        button_frame.pack(pady=10)

        tk.Button(
            button_frame,
            text="Add PDFs",
            command=self.add_pdfs,
            width=15
        ).grid(row=0, column=0, padx=5)

        tk.Button(
            button_frame,
            text="Move Up",
            command=self.move_up,
            width=15
        ).grid(row=0, column=1, padx=5)

        tk.Button(
            button_frame,
            text="Move Down",
            command=self.move_down,
            width=15
        ).grid(row=0, column=2, padx=5)

        tk.Button(
            button_frame,
            text="Remove",
            command=self.remove_pdf,
            width=15
        ).grid(row=0, column=3, padx=5)

        tk.Button(
            root,
            text="Merge & Save",
            command=self.merge_pdfs,
            width=25,
            bg="#2E7D32",
            fg="white",
            font=("Arial", 11, "bold")
        ).pack(pady=20)

    def refresh_list(self):
        self.listbox.delete(0, tk.END)

        for index, file in enumerate(self.files, start=1):
            self.listbox.insert(
                tk.END,
                f"{index}. {Path(file).name}"
            )

    def add_pdfs(self):
        selected_files = filedialog.askopenfilenames(
            title="Select PDF Files",
            filetypes=[("PDF Files", "*.pdf")]
        )

        for file in selected_files:
            if file not in self.files:
                self.files.append(file)

        self.refresh_list()

    def remove_pdf(self):
        selected = self.listbox.curselection()

        if selected:
            self.files.pop(selected[0])
            self.refresh_list()

    def move_up(self):
        selected = self.listbox.curselection()

        if selected and selected[0] > 0:
            index = selected[0]

            self.files[index - 1], self.files[index] = (
                self.files[index],
                self.files[index - 1]
            )

            self.refresh_list()
            self.listbox.selection_set(index - 1)

    def move_down(self):
        selected = self.listbox.curselection()

        if selected and selected[0] < len(self.files) - 1:
            index = selected[0]

            self.files[index + 1], self.files[index] = (
                self.files[index],
                self.files[index + 1]
            )

            self.refresh_list()
            self.listbox.selection_set(index + 1)

    def merge_pdfs(self):
        if len(self.files) < 2:
            messagebox.showwarning(
                "Not Enough Files",
                "Please select at least two PDF files."
            )
            return

        output_file = filedialog.asksaveasfilename(
            title="Save Merged PDF",
            defaultextension=".pdf",
            filetypes=[("PDF Files", "*.pdf")]
        )

        if not output_file:
            return

        if Path(output_file).resolve() in {
            Path(file).resolve() for file in self.files
        }:
            messagebox.showerror(
                "Invalid Output",
                "Choose a different filename to avoid overwriting a source PDF."
            )
            return

        writer = PdfWriter()

        try:
            for file in self.files:
                reader = PdfReader(file)

                for page in reader.pages:
                    writer.add_page(page)

            with open(output_file, "wb") as output:
                writer.write(output)

            messagebox.showinfo(
                "Success",
                f"PDF files merged successfully!\n\n{output_file}"
            )

        except Exception as error:
            messagebox.showerror(
                "Merge Failed",
                str(error)
            )

        finally:
            writer.close()


if __name__ == "__main__":
    root = tk.Tk()
    app = PDFMergerApp(root)
    root.mainloop()
    