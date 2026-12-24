import customtkinter as ctk
from tkinter import filedialog, messagebox
import os
from PIL import Image

import src.halftone as halftone

class Window(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.image_path = None

        self.title("HTQRCodeGen")
        self.geometry("700x560")
        self.configure(bg="#2E3440")  # Background color

        # Frame that holds and centers the widgets
        self.main_frame = ctk.CTkFrame(self, fg_color="#3B4252")
        self.main_frame.pack(fill="both", expand=True)

        # Title
        self.title_label = ctk.CTkLabel(
            self.main_frame, text="HTQRCodeGen", font=("Arial", 24, "bold"), text_color="#88C0D0"
        )
        self.title_label.grid(row=0, column=0, columnspan=2, pady=(10, 20))

        # Image picker
        self.image_button = ctk.CTkButton(
            self.main_frame, text="Select Image Input", command=self.select_image,
            fg_color="#88C0D0", text_color="#2E3440", width=200
        )
        self.image_button.grid(row=1, column=0, columnspan=2, pady=10)

        # Shows the selected image path
        self.image_label = ctk.CTkLabel(self.main_frame, text="", text_color="#D8DEE9", wraplength=400)
        self.image_label.grid(row=2, column=0, columnspan=2, pady=5)

        # Data to encode
        self.data_string = ctk.CTkEntry(
            self.main_frame, placeholder_text="Data String", fg_color="#4C566A", text_color="#D8DEE9"
        )
        self.data_string.grid(row=3, column=0, columnspan=2, pady=10)

        # Error correction level
        self.error_label = ctk.CTkLabel(self.main_frame, text="Redundancy (error correction level):", text_color="#D8DEE9")
        self.error_label.grid(row=4, column=0, columnspan=2, pady=(10, 5))

        self.dropdown_var = ctk.StringVar(value="High (30%)")
        self.dropdown_menu = ctk.CTkOptionMenu(
            self.main_frame,
            variable=self.dropdown_var,
            values=["Low (7%)", "Medium (15%)", "Quartile (25%)", "High (30%)"],
            fg_color="#4C566A",
            text_color="#D8DEE9",
            width=200,
        )
        self.dropdown_menu.grid(row=5, column=0, columnspan=2, pady=10)

        # Colorful mode
        self.switch_var = ctk.BooleanVar(value=False)
        self.switch = ctk.CTkSwitch(
            self.main_frame, text="Colorful QRCode", variable=self.switch_var, onvalue=True, offvalue=False,
            fg_color="#4C566A", text_color="#D8DEE9"
        )
        self.switch.grid(row=6, column=0, columnspan=2, pady=(10, 5))

        # White margin (quiet zone): needed when the code is placed on a dark or busy background
        self.margin_var = ctk.BooleanVar(value=False)
        self.margin_switch = ctk.CTkSwitch(
            self.main_frame, text="White margin (for dark backgrounds)", variable=self.margin_var,
            onvalue=True, offvalue=False, fg_color="#4C566A", text_color="#D8DEE9"
        )
        self.margin_switch.grid(row=7, column=0, columnspan=2, pady=(5, 10))

        # Output file name
        self.output_name = ctk.CTkEntry(
            self.main_frame, placeholder_text="Output Name", fg_color="#4C566A", text_color="#D8DEE9"
        )
        self.output_name.grid(row=8, column=0, columnspan=2, pady=10)

        # Generate
        self.generate_button = ctk.CTkButton(
            self.main_frame, text="Generate Synth", command=self.generate,
            fg_color="#88C0D0", text_color="#2E3440", width=200
        )
        self.generate_button.grid(row=9, column=0, columnspan=2, pady=(20, 5))

        # Result of the last generation
        self.status_label = ctk.CTkLabel(self.main_frame, text="", text_color="#A3BE8C", wraplength=400)
        self.status_label.grid(row=10, column=0, columnspan=2, pady=5)

        # Column spacing
        self.main_frame.grid_columnconfigure(0, weight=1)
        self.main_frame.grid_columnconfigure(1, weight=1)

    def run(self):
        self.mainloop()

    def select_image(self):
        file_path = filedialog.askopenfilename(
            initialdir=os.getcwd(),
            title="Select Image",
            filetypes=[("Image Files (*.jpg *.png *.jpeg)", "*.jpg *.png *.jpeg")]
        )
        if file_path:
            self.image_path = file_path
            self.image_label.configure(text=f"Selected image: {file_path}")

    def show_error(self, message):
        messagebox.showerror("HTQRCodeGen", message, parent=self)

    def generate(self):
        if not self.image_path:
            self.show_error("Select an input image.")
            return

        data = self.data_string.get()
        if not data:
            self.show_error("Enter the data to encode.")
            return

        output_name = self.output_name.get().strip()
        if not output_name:
            self.show_error("Enter an output name.")
            return
        if not output_name.lower().endswith(".png"):
            output_name += ".png"

        error_level = self.dropdown_var.get()[0].lower()
        try:
            image = Image.open(self.image_path)
            result = halftone.generate(image, data, error=error_level, colorful=self.switch_var.get(),
                                       border=4 if self.margin_var.get() else 0)
            result.save(output_name)
        except ValueError as e:
            self.show_error(str(e))
            return
        except OSError as e:  # unreadable image, or the output can't be written
            self.show_error(f"Could not generate the QR code:\n{e}")
            return

        self.status_label.configure(text=f"Saved {os.path.abspath(output_name)}")
        result.show()
