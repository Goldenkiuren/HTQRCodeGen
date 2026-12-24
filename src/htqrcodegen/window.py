"""The HTQRCodeGen window: pick a picture, type a URL, tune the look while a live preview
shows whether the code still scans, then save it."""
import argparse
import os
import queue
import threading
from tkinter import filedialog, messagebox

import customtkinter as ctk
from PIL import Image

from . import halftone, i18n, scancheck

# Nord palette
BG, PANEL, FIELD = "#2E3440", "#3B4252", "#4C566A"
TEXT, ACCENT = "#D8DEE9", "#88C0D0"
RATING_COLORS = {"good": "#A3BE8C", "fair": "#EBCB8B", "poor": "#D08770", "fails": "#BF616A"}
PREVIEW = 440
DEBOUNCE_MS = 250


class Window(ctk.CTk):
    def __init__(self, lang=None):
        super().__init__()
        self.lang = lang if lang in i18n.LANGUAGES else i18n.system_language()
        self.image_path = None
        self._image = None          # the loaded input picture
        self._result = None         # (params, generated image) of the last finished preview
        # What the preview area shows: None, ("result", check, size) or ("error", kind, detail).
        self._shown = None
        self._job = 0               # increases with every requested preview; stale results are dropped
        self._pending = None        # id of the scheduled (debounced) preview
        self._results = queue.Queue()
        self._level, self._detail = "h", 4

        self.title("HTQRCodeGen")
        self.geometry("900x640")
        self.minsize(860, 620)
        self.configure(fg_color=BG)

        controls = ctk.CTkFrame(self, fg_color=PANEL, width=360)
        controls.pack(side="left", fill="y", padx=(12, 6), pady=12)
        controls.pack_propagate(False)
        preview = ctk.CTkFrame(self, fg_color=PANEL)
        preview.pack(side="left", fill="both", expand=True, padx=(6, 12), pady=12)

        ctk.CTkLabel(controls, text="HTQRCodeGen", font=("Arial", 24, "bold"),
                     text_color=ACCENT).pack(pady=(14, 4))
        self.lang_var = ctk.StringVar(value=self.lang.upper())
        ctk.CTkSegmentedButton(controls, values=["EN", "PT"], variable=self.lang_var,
                               command=lambda v: self.set_language(v.lower())).pack(pady=(0, 8))

        self.image_button = ctk.CTkButton(controls, command=self.select_image,
                                          fg_color=ACCENT, text_color=BG, width=220)
        self.image_button.pack(pady=(4, 2))
        self.image_label = ctk.CTkLabel(controls, text_color=TEXT, wraplength=320)
        self.image_label.pack(pady=(0, 8))

        self.data_string = ctk.CTkEntry(controls, fg_color=FIELD, text_color=TEXT, width=300)
        self.data_string.pack(pady=6)
        self.data_string.bind("<KeyRelease>", lambda e: self.schedule_preview())

        self.error_label = self._label(controls)
        self.level_var = ctk.StringVar()
        self.level_menu = ctk.CTkOptionMenu(controls, variable=self.level_var, fg_color=FIELD,
                                            text_color=TEXT, width=220, command=self.on_level)
        self.level_menu.pack(pady=(0, 6))

        self.detail_label = self._label(controls)
        self.detail_var = ctk.StringVar()
        self.detail_buttons = ctk.CTkSegmentedButton(controls, variable=self.detail_var,
                                                     command=self.on_detail)
        self.detail_buttons.pack(pady=(0, 8))

        self.switch_var = ctk.BooleanVar(value=False)
        self.colorful_switch = ctk.CTkSwitch(controls, variable=self.switch_var, fg_color=FIELD,
                                             text_color=TEXT, command=self.on_mode_change)
        self.colorful_switch.pack(pady=4)
        self.margin_var = ctk.BooleanVar(value=False)
        self.margin_switch = ctk.CTkSwitch(controls, variable=self.margin_var, fg_color=FIELD,
                                           text_color=TEXT, command=self.schedule_preview)
        self.margin_switch.pack(pady=4)

        # Black-and-white only: shifts the picture's gray levels before the black/white cutoff.
        self.brightness_label = self._label(controls)
        self.brightness_var = ctk.IntVar(value=0)
        self.brightness_slider = ctk.CTkSlider(controls, from_=-100, to=100, number_of_steps=40,
                                               variable=self.brightness_var, width=260,
                                               command=lambda _: self.on_slider())
        self.brightness_slider.pack()

        # Colorful only: how far data dots are pushed from the picture's colors (tint margin).
        self.strength_label = self._label(controls)
        self.strength_var = ctk.IntVar(value=halftone.DEFAULT_TINT_MARGIN["h"])
        self.strength_slider = ctk.CTkSlider(controls, from_=0, to=80, number_of_steps=16,
                                             variable=self.strength_var, width=260,
                                             command=lambda _: self.on_slider())
        self.strength_slider.pack()

        self.save_button = ctk.CTkButton(controls, command=self.save,
                                         fg_color=ACCENT, text_color=BG, width=220)
        self.save_button.pack(side="bottom", pady=16)

        self.preview_label = ctk.CTkLabel(preview, text_color=TEXT, width=PREVIEW, height=PREVIEW)
        self.preview_label.pack(pady=(20, 10))
        self.verdict_label = ctk.CTkLabel(preview, text="", font=("Arial", 18, "bold"))
        self.verdict_label.pack()
        self.result_label = ctk.CTkLabel(preview, text="", text_color=TEXT, wraplength=420)
        self.result_label.pack(pady=(2, 10))

        self.apply_language()
        self.on_mode_change(schedule=False)
        self.after(50, self._poll_results)

    def _label(self, parent):
        label = ctk.CTkLabel(parent, text="", text_color=TEXT)
        label.pack(pady=(8, 0))
        return label

    def t(self, key):
        return i18n.STRINGS[self.lang][key]

    def run(self):
        self.mainloop()

    def show_error(self, message):
        messagebox.showerror("HTQRCodeGen", message, parent=self)

    # ---- language ---------------------------------------------------------------------------

    def set_language(self, lang):
        self.lang = lang
        self.lang_var.set(lang.upper())
        self.apply_language()

    def apply_language(self):
        """Put every visible text in the current language; settings and the preview stay as they are."""
        self.image_button.configure(text=self.t("select_image"))
        name = os.path.basename(self.image_path) if self.image_path else self.t("no_image")
        self.image_label.configure(text=name)
        self.data_string.configure(placeholder_text=self.t("data_placeholder"))
        self.error_label.configure(text=self.t("error_label"))
        levels = self.t("levels")
        self.level_menu.configure(values=list(levels.values()))
        self.level_var.set(levels[self._level])
        self.detail_label.configure(text=self.t("detail_label"))
        details = self.t("details")
        self.detail_buttons.configure(values=list(details.values()))
        self.detail_var.set(details[self._detail])
        self.colorful_switch.configure(text=self.t("colorful"))
        self.margin_switch.configure(text=self.t("margin"))
        self.save_button.configure(text=self.t("save"))
        self.on_slider(schedule=False)
        self._render_status()

    # ---- settings ---------------------------------------------------------------------------

    def params(self):
        """Current settings as generate() keyword arguments (read on the Tk thread)."""
        return {
            "data": self.data_string.get(),
            "error": self._level,
            "colorful": self.switch_var.get(),
            "border": 4 if self.margin_var.get() else 0,
            "detail": self._detail,
            "brightness": self.brightness_var.get(),
            "tint_margin": self.strength_var.get(),
        }

    def on_level(self, shown):
        self._level = next(k for k, v in self.t("levels").items() if v == shown)
        # Lower levels repair fewer misread modules, so they start with stronger colorful dots.
        self.strength_var.set(halftone.DEFAULT_TINT_MARGIN[self._level])
        self.on_slider()

    def on_detail(self, shown):
        self._detail = next(k for k, v in self.t("details").items() if v == shown)
        self.schedule_preview()

    def on_mode_change(self, schedule=True):
        colorful = self.switch_var.get()
        self.brightness_slider.configure(state="disabled" if colorful else "normal")
        self.strength_slider.configure(state="normal" if colorful else "disabled")
        if schedule:
            self.schedule_preview()

    def on_slider(self, schedule=True):
        self.brightness_label.configure(text=self.t("brightness").format(value=self.brightness_var.get()))
        self.strength_label.configure(text=self.t("strength").format(value=self.strength_var.get()))
        if schedule:
            self.schedule_preview()

    def select_image(self):
        file_path = filedialog.askopenfilename(
            parent=self, initialdir=os.getcwd(), title=self.t("dialog_open"),
            filetypes=[(self.t("filetype_images"), "*.png *.jpg *.jpeg *.webp *.bmp *.gif"),
                       (self.t("filetype_all"), "*")],
        )
        if not file_path:
            return
        try:
            image = Image.open(file_path)
            image.load()
        except OSError as e:
            self.show_error(self.t("open_failed").format(error=e))
            return
        self.image_path, self._image = file_path, image
        self.image_label.configure(text=os.path.basename(file_path))
        self.schedule_preview()

    # ---- preview ----------------------------------------------------------------------------

    def schedule_preview(self):
        """Regenerate shortly after the last change, so dragging a slider doesn't queue dozens of jobs."""
        if self._pending is not None:
            self.after_cancel(self._pending)
        self._pending = self.after(DEBOUNCE_MS, self._start_preview)

    def _start_preview(self):
        self._pending = None
        params = self.params()
        if self._image is None or not params["data"]:
            return
        self._job += 1
        self.verdict_label.configure(text=self.t("generating"), text_color=TEXT)
        threading.Thread(target=self._work, args=(self._job, self._image, params), daemon=True).start()

    def _work(self, job, image, params):
        """Runs off the Tk thread: generate and scan-check, then hand the result back through the queue."""
        try:
            result = halftone.generate(image, **params)
            self._results.put((job, params, result, scancheck.check(result, params["data"]), None))
        except halftone.DataTooLongError as e:
            self._results.put((job, params, None, None, ("too_long", e.error.lower())))
        except (ValueError, OSError) as e:
            self._results.put((job, params, None, None, ("other", str(e))))

    def _poll_results(self):
        try:
            while True:
                job, params, result, check, error = self._results.get_nowait()
                if job == self._job:  # drop results of settings that have since changed
                    self._show(params, result, check, error)
        except queue.Empty:
            pass
        self.after(50, self._poll_results)

    def _show(self, params, result, check, error):
        if error:
            self._result = None
            self._set_preview(Image.new("RGB", (PREVIEW, PREVIEW), PANEL))
            self._shown = ("error",) + error
        else:
            self._result = (params, result)
            self._set_preview(result.convert("RGB").resize((PREVIEW, PREVIEW), Image.LANCZOS))
            self._shown = ("result", check, result.size)
        self._render_status()

    def _render_status(self):
        """Verdict and details under the preview, in the current language."""
        if self._shown is None:
            if self._image is None or not self.data_string.get():
                self.preview_label.configure(text=self.t("preview_hint"))
            return
        if self._shown[0] == "error":
            _, kind, arg = self._shown
            self.verdict_label.configure(text=self.t("cant_generate"), text_color=RATING_COLORS["fails"])
            message = self._too_long_message(arg) if kind == "too_long" else arg
            self.result_label.configure(text=message)
            return
        _, check, (width, height) = self._shown
        key, _ = scancheck.rating(check)
        self.verdict_label.configure(text=self.t("ratings")[key], text_color=RATING_COLORS[key])
        self.result_label.configure(text=self.t("result_line").format(
            blur=i18n.number(check["blur"], self.lang), width=width, height=height))

    def _too_long_message(self, level):
        return self.t("too_long").format(level=i18n.LEVEL_NAMES[self.lang][level])

    def _set_preview(self, picture):
        image = ctk.CTkImage(light_image=picture, dark_image=picture, size=(PREVIEW, PREVIEW))
        self.preview_label.configure(image=image, text="")
        # Only drop the old image after the label has switched; Tk errors if it vanishes while shown.
        self._preview_image = image

    # ---- save -------------------------------------------------------------------------------

    def save(self):
        params = self.params()
        if self._image is None:
            self.show_error(self.t("need_image"))
            return
        if not params["data"]:
            self.show_error(self.t("need_data"))
            return
        if self._result is not None and self._result[0] == params:
            result = self._result[1]
        else:  # the preview is out of date (or failed): generate now
            try:
                result = halftone.generate(self._image, **params)
            except halftone.DataTooLongError as e:
                self.show_error(self._too_long_message(e.error.lower()))
                return
            except (ValueError, OSError) as e:
                self.show_error(str(e))
                return
        path = filedialog.asksaveasfilename(
            parent=self, title=self.t("dialog_save"), defaultextension=".png",
            initialfile="qrcode.png", filetypes=[(self.t("filetype_png"), "*.png")],
        )
        if not path:
            return
        try:
            result.save(path)
        except (OSError, ValueError) as e:
            self.show_error(self.t("save_failed").format(error=e))
            return
        self.result_label.configure(text=self.t("saved").format(path=path))


def main(argv=None):
    parser = argparse.ArgumentParser(prog="htqrcodegen", description="Halftone QR code generator.")
    parser.add_argument("--lang", choices=i18n.LANGUAGES,
                        help="window language (default: the system language)")
    args = parser.parse_args(argv)
    Window(lang=args.lang).run()


if __name__ == "__main__":
    main()
