import os
import threading
import re
import json
from tkinter import Tk, filedialog, Button, Label, Text, Scrollbar, Entry, Frame, END, messagebox, ttk, Canvas, Toplevel
from tkinter import StringVar, IntVar, BooleanVar, Checkbutton, Scale, HORIZONTAL, VERTICAL
from PIL import Image, ImageGrab, ImageTk, ImageEnhance
import logging

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s', filename='ascii_converter.log')
logger = logging.getLogger('ImageToAsciiConverter')

class ImageToAsciiConverter:
    ASCII_SETS = {
        'block': '\u2588',
        'shade_dark': '\u2593',
        'shade_medium': '\u2592',
        'shade_light': '\u2591',
        'hash': '#',
        'at': '@',
        'star': '*',
        'dot': '.',
    }
    
    THEMES = {
        'light': {'bg': '#f8f8f8', 'fg': '#222222', 'button_bg': '#e0e0e0', 'button_fg': '#222222',
                  'entry_bg': '#ffffff', 'entry_fg': '#222222', 'select_bg': '#cce6ff',
                  'text_bg': '#ffffff', 'text_fg': '#222222'},
        'dark': {'bg': '#23272e', 'fg': '#f8f8f8', 'button_bg': '#2d333b', 'button_fg': '#f8f8f8',
                 'entry_bg': '#2d333b', 'entry_fg': '#f8f8f8', 'select_bg': '#3b4252',
                 'text_bg': '#23272e', 'text_fg': '#f8f8f8'}
    }
    
    def __init__(self, root):
        self.root = root
        self.root.title("ASCII Art Converter")
        self.root.geometry("1200x800")
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)
        
        self.dark_mode_var = BooleanVar(value=True)
        self.max_width_var = IntVar(value=25)
        self.max_height_var = IntVar(value=30)
        self.symbol_limit_var = IntVar(value=6000)
        self.simplify_colors_var = BooleanVar(value=False)
        self.status_var = StringVar(value="Ready")
        self.brightness_var = IntVar(value=100)
        self.invert_colors_var = BooleanVar(value=False)
        self.contrast_var = IntVar(value=100)
        self.symbol_var = StringVar(value=self.ASCII_SETS['block'])
        self.preview_panel_visible = BooleanVar(value=True)
        self.preview_scale_var = IntVar(value=4)
        
        self.ascii_preview_data = []
        self.last_image = None
        self.processing = False
        self.crop_window = None
        self.presets_file = "presets.json"
        self.load_presets()
        
        self.message_canvas = Canvas(self.root, width=350, height=60, highlightthickness=2)
        self.create_rounded_rect_method()
        self.message_canvas.place_forget()
        
        self.create_ui()
        self.apply_theme()
        self.setup_hotkeys()
    
    def create_rounded_rect_method(self):
        def _create_rounded_rect(canvas, x1, y1, x2, y2, radius=10, **kwargs):
            points = []
            for x, y in [(x1, y1+radius), (x1, y1), (x1+radius, y1), (x2-radius, y1), (x2, y1),
                        (x2, y1+radius), (x2, y2-radius), (x2, y2), (x2-radius, y2),
                        (x1+radius, y2), (x1, y2), (x1, y2-radius)]:
                points.extend([x, y])
            return canvas.create_polygon(points, smooth=True, **kwargs)
        Canvas.create_rounded_rect = _create_rounded_rect
    
    def create_ui(self):
        self.title_label = Label(self.root, text="ASCII Art Converter", font=("Arial", 18, "bold"))
        self.title_label.pack(pady=10)
        
        self.main_container = Frame(self.root)
        self.main_container.pack(fill="both", expand=True, padx=10, pady=10)
        
        self.control_frame = Frame(self.main_container, width=250)
        self.control_frame.pack(side="left", fill="y", padx=5)
        
        buttons_frame = Frame(self.control_frame)
        buttons_frame.pack(fill="x", pady=5)
        
        theme_frame = Frame(buttons_frame)
        theme_frame.pack(fill="x", pady=2)
        self.theme_button = Button(theme_frame, text="Toggle Theme", command=self.toggle_theme, width=25)
        self.theme_button.pack()
        
        self.create_button(buttons_frame, "Open Image", self.open_file)
        self.create_button(buttons_frame, "Paste from Clipboard", self.paste_from_clipboard)
        self.create_button(buttons_frame, "Crop Image", self.open_crop_tool)
        self.create_button(buttons_frame, "Copy to Clipboard", self.copy_to_clipboard)
        self.create_button(buttons_frame, "Reprocess", self.same_photo)
        self.create_button(buttons_frame, "Auto Enhance", self.auto_enhance)
        self.create_button(buttons_frame, "Save as Text", self.save_as_text)
        self.create_button(buttons_frame, "Export as PNG", self.export_ascii_as_image)
        self.create_button(buttons_frame, "Save Preset", self.save_preset)
        self.create_button(buttons_frame, "Load Preset", self.load_preset)
        self.create_button(buttons_frame, "Toggle Preview", self.toggle_ascii_preview)
        self.create_button(buttons_frame, "Help (F1)", self.show_hotkeys_help)
        
        settings_frame = Frame(self.control_frame)
        settings_frame.pack(fill="x", pady=5)
        Label(settings_frame, text="Settings", font=("Arial", 12, "bold")).pack(anchor="w")
        
        self.create_setting_field(settings_frame, "Max Width:", self.max_width_var, 6)
        self.create_setting_field(settings_frame, "Max Height:", self.max_height_var, 6)
        self.create_setting_field(settings_frame, "Symbol Limit:", self.symbol_limit_var, 8)
        
        symbol_frame = Frame(settings_frame)
        symbol_frame.pack(fill="x", pady=2)
        Label(symbol_frame, text="Symbol:").pack(side="left")
        symbol_combo = ttk.Combobox(symbol_frame, textvariable=self.symbol_var, 
                                    values=list(self.ASCII_SETS.values()), width=5)
        symbol_combo.pack(side="right")
        
        brightness_frame = Frame(settings_frame)
        brightness_frame.pack(fill="x", pady=2)
        Label(brightness_frame, text="Brightness:").pack(side="left")
        Scale(brightness_frame, variable=self.brightness_var, from_=50, to=150, 
              orient=HORIZONTAL).pack(side="right", fill="x", expand=True)
        
        contrast_frame = Frame(settings_frame)
        contrast_frame.pack(fill="x", pady=2)
        Label(contrast_frame, text="Contrast:").pack(side="left")
        Scale(contrast_frame, variable=self.contrast_var, from_=50, to=150, 
              orient=HORIZONTAL).pack(side="right", fill="x", expand=True)
        
        Button(settings_frame, text="Reset Settings", command=self.reset_settings).pack(anchor="w", pady=3)
        Checkbutton(settings_frame, text="Simplify Colors", variable=self.simplify_colors_var).pack(anchor="w", pady=2)
        Checkbutton(settings_frame, text="Invert Colors", variable=self.invert_colors_var).pack(anchor="w", pady=2)
        
        preview_frame = Frame(self.control_frame)
        preview_frame.pack(fill="x", pady=5)
        Label(preview_frame, text="Preview", font=("Arial", 12, "bold")).pack(anchor="w")
        self.preview_label = Label(preview_frame, text="No image", height=8, relief="sunken", bd=2)
        self.preview_label.pack(fill="x", pady=3)
        
        status_frame = Frame(self.control_frame)
        status_frame.pack(fill="x", side="bottom", pady=3)
        Label(status_frame, textvariable=self.status_var, relief="sunken", anchor="w").pack(fill="x")
        
        self.progress_bar = ttk.Progressbar(self.control_frame, orient=HORIZONTAL, length=200, mode="determinate")
        self.progress_bar.pack(fill="x", side="bottom", pady=3)
        
        center_frame = Frame(self.main_container)
        center_frame.pack(side="left", fill="both", expand=True, padx=5)
        
        info_frame = Frame(center_frame)
        info_frame.pack(fill="x", pady=10)
        self.size_info = Label(info_frame, text="Size: -", font=("Arial", 16, "bold"))
        self.size_info.pack(side="left", padx=5)
        self.chars_info = Label(info_frame, text="Symbols: -/-", font=("Arial", 16, "bold"))
        self.chars_info.pack(side="right", padx=5)
        
        text_scroll = Scrollbar(center_frame)
        text_scroll.pack(side="right", fill="y")
        self.result_text = Text(center_frame, wrap="word", yscrollcommand=text_scroll.set, 
                               height=30, width=70, font=("Consolas", 9))
        self.result_text.pack(fill="both", expand=True)
        text_scroll.config(command=self.result_text.yview)
        
        self.preview_frame = Frame(self.main_container, width=280, relief="sunken", bd=1)
        self.preview_frame.pack(side="right", fill="y", padx=5)
        self.create_ascii_preview_panel()
    
    def create_ascii_preview_panel(self):
        preview_header = Frame(self.preview_frame)
        preview_header.pack(fill="x", pady=3)
        Label(preview_header, text="ASCII Preview", font=("Arial", 11, "bold")).pack(side="left")
        Button(preview_header, text="X", width=2, command=self.toggle_ascii_preview).pack(side="right")
        
        scale_frame = Frame(self.preview_frame)
        scale_frame.pack(fill="x", pady=3)
        Label(scale_frame, text="Scale:").pack(side="left")
        Scale(scale_frame, variable=self.preview_scale_var, from_=2, to=10, 
              orient=HORIZONTAL, command=self.update_ascii_preview).pack(side="right", fill="x", expand=True)
        
        canvas_frame = Frame(self.preview_frame)
        canvas_frame.pack(fill="both", expand=True, pady=2)
        
        h_scroll = Scrollbar(canvas_frame, orient=HORIZONTAL)
        h_scroll.pack(side="bottom", fill="x")
        v_scroll = Scrollbar(canvas_frame, orient=VERTICAL)
        v_scroll.pack(side="right", fill="y")
        
        self.ascii_canvas = Canvas(canvas_frame, xscrollcommand=h_scroll.set, yscrollcommand=v_scroll.set,
                                  bg="white", width=200, height=250)
        self.ascii_canvas.pack(side="left", fill="both", expand=True)
        h_scroll.config(command=self.ascii_canvas.xview)
        v_scroll.config(command=self.ascii_canvas.yview)
        
        self.preview_stats = Label(self.preview_frame, text="No data", font=("Arial", 8), relief="sunken")
        self.preview_stats.pack(fill="x", pady=2)
        
        self.photo_preview_label = Label(self.preview_frame, text="No photo", height=4, relief="sunken", bd=1)
        self.photo_preview_label.pack(fill="x", pady=3)
    
    def create_button(self, parent, text, command, width=25):
        Button(parent, text=text, command=command, width=width).pack(pady=2)
    
    def create_setting_field(self, parent, label_text, variable, width):
        frame = Frame(parent)
        frame.pack(fill="x", pady=2)
        Label(frame, text=label_text).pack(side="left")
        Entry(frame, textvariable=variable, width=width).pack(side="right")
    
    def setup_hotkeys(self):
        bindings = {
            '<Control-o>': self.open_file, '<Control-s>': self.save_as_text,
            '<Control-e>': self.export_ascii_as_image, '<Control-v>': self.paste_from_clipboard,
            '<Control-c>': self.copy_to_clipboard, '<Control-r>': self.same_photo,
            '<Control-t>': self.toggle_theme, '<Control-x>': self.open_crop_tool,
            '<Control-p>': self.toggle_ascii_preview, '<Control-q>': self.on_closing,
            '<F1>': self.show_hotkeys_help, '<F5>': self.auto_enhance, '<Escape>': self.close_crop_tool
        }
        for key, cmd in bindings.items():
            try:
                self.root.bind(key, lambda e, c=cmd: c())
            except Exception as e:
                logger.warning(f"Failed to bind key {key}: {e}")
    
    def show_hotkeys_help(self):
        help_text = """Hotkeys:
Ctrl+O - Open Image
Ctrl+S - Save as Text
Ctrl+E - Export as PNG
Ctrl+V - Paste from Clipboard
Ctrl+C - Copy to Clipboard
Ctrl+R - Reprocess
Ctrl+X - Crop Image
Ctrl+T - Toggle Theme
Ctrl+P - Toggle Preview
F1 - Help
F5 - Auto Enhance
Ctrl+Q - Exit
ESC - Cancel"""
        messagebox.showinfo("Hotkeys", help_text)
    
    def apply_theme(self):
        theme = self.THEMES['dark' if self.dark_mode_var.get() else 'light']
        self.root.configure(bg=theme['bg'])
        self.title_label.configure(bg=theme['bg'], fg=theme['fg'])
        theme_text = "Light Theme" if self.dark_mode_var.get() else "Dark Theme"
        self.theme_button.configure(text=theme_text, bg=theme['button_bg'], fg=theme['button_fg'])
        self._apply_theme_recursive(self.root, theme)
    
    def _apply_theme_recursive(self, widget, theme):
        try:
            wc = widget.winfo_class()
            if wc == 'Frame': widget.configure(bg=theme['bg'])
            elif wc == 'Label': widget.configure(bg=theme['bg'], fg=theme['fg'])
            elif wc == 'Button': widget.configure(bg=theme['button_bg'], fg=theme['button_fg'])
            elif wc == 'Entry': widget.configure(bg=theme['entry_bg'], fg=theme['entry_fg'])
            elif wc == 'Text': widget.configure(bg=theme['text_bg'], fg=theme['text_fg'])
            elif wc == 'Checkbutton': widget.configure(bg=theme['bg'], fg=theme['fg'], selectcolor=theme['entry_bg'])
            elif wc == 'Scale': widget.configure(bg=theme['bg'], fg=theme['fg'])
            elif wc == 'Canvas': widget.configure(bg=theme['text_bg'])
            for child in widget.winfo_children():
                self._apply_theme_recursive(child, theme)
        except: pass
    
    def toggle_theme(self):
        self.dark_mode_var.set(not self.dark_mode_var.get())
        self.apply_theme()
        self.show_custom_message(f"Theme: {'Dark' if self.dark_mode_var.get() else 'Light'}", "info")
    
    def show_custom_message(self, message, msg_type="info"):
        colors = {"info": ("#3498db", "#ffffff"), "success": ("#27ae60", "#ffffff"),
                 "warning": ("#f39c12", "#ffffff"), "error": ("#e74c3c", "#ffffff")}
        bg_color, text_color = colors.get(msg_type, colors["info"])
        self.message_canvas.configure(bg=bg_color, highlightbackground=bg_color)
        self.message_canvas.delete("all")
        self.message_canvas.create_rounded_rect(5, 5, 345, 55, radius=10, fill=bg_color, outline=bg_color)
        self.message_canvas.create_text(175, 30, text=message, font=("Arial", 10, "bold"), 
                                       fill=text_color, width=320)
        self.message_canvas.place(relx=0.5, rely=0.5, anchor="center")
        self.root.after(2500, self.message_canvas.place_forget)
    
    def resize_image(self, image, max_width=None, max_height=None):
        if max_width is None: max_width = self.max_width_var.get()
        if max_height is None: max_height = self.max_height_var.get()
        max_width = max_width if max_width > 0 else float('inf')
        max_height = max_height if max_height > 0 else float('inf')
        width, height = image.size
        if width > max_width or height > max_height:
            aspect_ratio = min(max_width / width, max_height / height)
            new_size = (int(width * aspect_ratio), int(height * aspect_ratio))
            return image.resize(new_size, Image.LANCZOS)
        return image
    
    def update_preview(self, image):
        if image:
            try:
                max_w, max_h = 280, 180
                width, height = image.size
                aspect = min(max_w / width, max_h / height)
                if aspect < 1:
                    new_size = (int(width * aspect), int(height * aspect))
                    preview_image = image.resize(new_size, Image.LANCZOS)
                else:
                    preview_image = image.copy()
                tk_image = ImageTk.PhotoImage(preview_image)
                self.preview_label.config(image=tk_image, height=None, text="")
                self.preview_label.image = tk_image
            except Exception as e:
                logger.error(f"Preview error: {e}")
                self.preview_label.config(text="Error", height=8, image="")
    
    def apply_image_enhancements(self, image):
        try:
            contrast_factor = self.contrast_var.get() / 100
            enhancer = ImageEnhance.Contrast(image)
            image = enhancer.enhance(contrast_factor)
            brightness_factor = self.brightness_var.get() / 100
            enhancer = ImageEnhance.Brightness(image)
            image = enhancer.enhance(brightness_factor)
            return image
        except Exception as e:
            logger.error(f"Enhancement error: {e}")
            return image
    
    def translate_image(self, image):
        try:
            self.processing = True
            self.status_var.set("Processing...")
            self.progress_bar["value"] = 0
            self.root.update_idletasks()
            
            image = image.convert("RGBA")
            self.last_image = image.copy()
            self.update_preview(image)
            
            max_width = self.max_width_var.get()
            max_height = self.max_height_var.get()
            symbol_limit = self.symbol_limit_var.get()
            simplify_colors = self.simplify_colors_var.get()
            selected_symbol = self.symbol_var.get()
            
            image = self.apply_image_enhancements(image)
            image = self.resize_image(image, max_width, max_height)
            image_w, image_h = image.size
            
            self.size_info.config(text=f"Size: {image_w}x{image_h}")
            self.result_text.delete(1.0, END)
            self.result_text.insert(END, f"Scaled: {image_w}x{image_h}\n\n")
            
            text = ""
            last_color = ""
            text_len = 0
            self.ascii_preview_data = []
            progress_increment = 100.0 / image_h
            
            for y in range(image_h):
                self.progress_bar["value"] = y * progress_increment
                if y % 5 == 0: self.root.update_idletasks()
                
                line = ""
                row_colors = []
                current_color = None
                char_count = 0
                
                for x in range(image_w):
                    r, g, b, a = image.getpixel((x, y))
                    if self.invert_colors_var.get():
                        r, g, b = 255-r, 255-g, 255-b
                    if r > 230 and g > 230 and b > 230:
                        r, g, b = 255, 255, 255
                    
                    if simplify_colors:
                        r_hex, g_hex, b_hex, a_hex = f"{r:02x}"[0], f"{g:02x}"[0], f"{b:02x}"[0], f"{a:02x}"[0]
                    else:
                        r_hex, g_hex, b_hex, a_hex = f"{r:02x}", f"{g:02x}", f"{b:02x}", f"{a:02x}"
                    
                    color = f"{r_hex}{g_hex}{b_hex}{a_hex}" if a != 255 else f"{r_hex}{g_hex}{b_hex}"
                    
                    if color != current_color:
                        if current_color is not None:
                            row_colors.append((current_color, char_count))
                        current_color = color
                        char_count = 1
                    else:
                        char_count += 1
                    
                    if color != last_color:
                        line += f"[color=#{color}]"
                        last_color = color
                    line += selected_symbol
                
                if current_color is not None:
                    row_colors.append((current_color, char_count))
                self.ascii_preview_data.append(row_colors)
                
                line += "\n"
                text_len += len(line)
                self.chars_info.config(text=f"Symbols: {text_len}/{symbol_limit}")
                
                if text_len > symbol_limit: break
                text += line
            
            self.progress_bar["value"] = 100
            self.status_var.set("Done!")
            self.result_text.insert(END, text)
            
            if self.preview_panel_visible.get():
                self.update_ascii_preview()
            
        except Exception as e:
            logger.error(f"Processing error: {e}")
            self.status_var.set(f"Error: {e}")
            self.show_custom_message(f"Error: {str(e)}", "error")
        finally:
            self.progress_bar["value"] = 0
            self.processing = False
    
    def update_ascii_preview(self, *args):
        if not self.preview_panel_visible.get() or not self.ascii_preview_data: return
        try:
            self.ascii_canvas.delete("all")
            scale = self.preview_scale_var.get()
            rows = len(self.ascii_preview_data)
            cols = max((sum(cc for _, cc in rd) for rd in self.ascii_preview_data), default=0)
            canvas_width = cols * scale if cols > 0 else 0
            canvas_height = rows * scale if rows > 0 else 0
            unique_colors = set()
            
            for y, row_data in enumerate(self.ascii_preview_data):
                x_pos = 0
                for color, char_count in row_data:
                    hex_color = f"#{color}" if not color.startswith('#') else color
                    unique_colors.add(hex_color)
                    rect_width = char_count * scale
                    self.ascii_canvas.create_rectangle(x_pos, y*scale, x_pos+rect_width, (y+1)*scale,
                                                      fill=hex_color, outline=hex_color)
                    x_pos += rect_width
            
            self.ascii_canvas.configure(scrollregion=(0, 0, canvas_width, canvas_height))
            
            img_w, img_h = (0, 0)
            if self.last_image:
                img_w, img_h = self.last_image.size
            stats = f"ASCII: {cols}x{rows} | Photo: {img_w}x{img_h} | Colors: {len(unique_colors)}"
            self.preview_stats.config(text=stats)
            
            if self.last_image:
                try:
                    img = self.last_image.copy()
                    w, h = img.size
                    aspect = min(canvas_width/w if canvas_width > 0 else 1, 
                               canvas_height/h if canvas_height > 0 else 1, 1.0)
                    new_w, new_h = int(w*aspect), int(h*aspect)
                    img = img.resize((new_w, new_h), Image.LANCZOS)
                    tk_img = ImageTk.PhotoImage(img)
                    self.photo_preview_label.config(image=tk_img, text="")
                    self.photo_preview_label.image = tk_img
                except: self.photo_preview_label.config(text="Error", image="")
            else:
                self.photo_preview_label.config(text="No photo", image="")
        except Exception as e:
            logger.error(f"Preview update error: {e}")
            self.preview_stats.config(text=f"Error: {str(e)}")
    
    def toggle_ascii_preview(self):
        if self.preview_panel_visible.get():
            self.preview_frame.pack_forget()
            self.preview_panel_visible.set(False)
            self.show_custom_message("Preview hidden", "info")
        else:
            self.preview_frame.pack(side="right", fill="y", padx=5)
            self.preview_panel_visible.set(True)
            self.show_custom_message("Preview shown", "info")
            if self.ascii_preview_data:
                self.update_ascii_preview()
    
    def auto_enhance(self):
        if self.processing or self.last_image is None:
            self.show_custom_message("No image to enhance", "warning")
            return
        try:
            self.status_var.set("Auto enhancing...")
            enhanced = self.last_image.copy()
            for enhancer_class, factor in [(ImageEnhance.Contrast, 1.2), 
                                           (ImageEnhance.Brightness, 1.1),
                                           (ImageEnhance.Color, 1.1), 
                                           (ImageEnhance.Sharpness, 1.2)]:
                enhancer = enhancer_class(enhanced)
                enhanced = enhancer.enhance(factor)
            self.process_image_thread(enhanced)
            self.show_custom_message("Image enhanced!", "success")
        except Exception as e:
            logger.error(f"Enhancement error: {e}")
            self.show_custom_message(f"Error: {str(e)}", "error")
    
    def process_image_thread(self, image):
        if self.processing: return
        thread = threading.Thread(target=self.translate_image, args=(image,))
        thread.daemon = True
        thread.start()
    
    def open_file(self):
        if self.processing: return
        file_path = filedialog.askopenfilename(
            filetypes=[("Images", "*.png;*.jpg;*.jpeg;*.bmp;*.gif")], title="Select Image")
        if file_path:
            try:
                self.status_var.set(f"Opening: {os.path.basename(file_path)}")
                image = Image.open(file_path)
                self.process_image_thread(image)
            except Exception as e:
                logger.error(f"File open error: {e}")
                self.show_custom_message(f"Error: {str(e)}", "error")
    
    def paste_from_clipboard(self):
        if self.processing: return
        try:
            self.status_var.set("Getting from clipboard...")
            clipboard_content = ImageGrab.grabclipboard()
            if clipboard_content is None:
                self.show_custom_message("Clipboard empty", "warning")
                return
            if isinstance(clipboard_content, list):
                image = None
                for item in clipboard_content:
                    if isinstance(item, str) and os.path.isfile(item):
                        try:
                            image = Image.open(item)
                            break
                        except: pass
                    elif isinstance(item, Image.Image):
                        image = item
                        break
                if image is None:
                    self.show_custom_message("No image in clipboard", "warning")
                    return
            else:
                image = clipboard_content
            self.process_image_thread(image)
        except Exception as e:
            logger.error(f"Clipboard error: {e}")
            self.show_custom_message(f"Error: {str(e)}", "error")
    
    def same_photo(self):
        if self.processing: return
        if self.last_image:
            self.status_var.set("Reprocessing...")
            self.process_image_thread(self.last_image.copy())
        else:
            self.show_custom_message("No previous image", "warning")
    
    def save_as_text(self):
        if self.processing: return
        try:
            ascii_content = self.result_text.get("1.0", END).strip()
            if not ascii_content:
                self.show_custom_message("No text to save", "warning")
                return
            pattern = r"Scaled:.*?\n\n"
            cleaned_content = re.sub(pattern, "", ascii_content, flags=re.DOTALL).strip()
            file_path = filedialog.asksaveasfilename(defaultextension=".txt",
                filetypes=[("Text files", "*.txt"), ("All files", "*.*")], title="Save ASCII Art")
            if file_path:
                with open(file_path, 'w', encoding='utf-8') as file:
                    file.write(cleaned_content)
                self.status_var.set(f"Saved: {os.path.basename(file_path)}")
                self.show_custom_message("Saved!", "success")
        except Exception as e:
            logger.error(f"Save error: {e}")
            self.show_custom_message(f"Error: {str(e)}", "error")
    
    def export_ascii_as_image(self):
        from PIL import ImageDraw, ImageFont
        if self.processing: return
        ascii_content = self.result_text.get("1.0", END).strip()
        if not ascii_content:
            self.show_custom_message("No ASCII to export", "warning")
            return
        pattern = r"Scaled:.*?\n\n"
        cleaned_content = re.sub(pattern, "", ascii_content, flags=re.DOTALL).strip()
        if not cleaned_content:
            self.show_custom_message("No ASCII to export", "warning")
            return
        try:
            font = ImageFont.truetype("consola.ttf", 14)
        except:
            font = ImageFont.load_default()
        lines = cleaned_content.splitlines()
        max_line_len = max((len(line) for line in lines), default=0)
        char_width, char_height = font.getsize("M")
        img_width = char_width * max_line_len + 20
        img_height = char_height * len(lines) + 20
        img = Image.new("RGB", (img_width, img_height), color=(255,255,255))
        draw = ImageDraw.Draw(img)
        for i, line in enumerate(lines):
            draw.text((10, 10 + i*char_height), line, font=font, fill=(0,0,0))
        file_path = filedialog.asksaveasfilename(defaultextension=".png",
            filetypes=[("PNG images", "*.png"), ("All files", "*.*")], title="Export ASCII as Image")
        if file_path:
            img.save(file_path)
            self.show_custom_message("Exported as PNG!", "success")
    
    def copy_to_clipboard(self):
        if self.processing: return
        try:
            ascii_content = self.result_text.get("1.0", END).strip()
            if not ascii_content:
                self.show_custom_message("No text to copy", "warning")
                return
            pattern = r"Scaled:.*?\n\n"
            cleaned_content = re.sub(pattern, "", ascii_content, flags=re.DOTALL).strip()
            if not cleaned_content:
                self.show_custom_message("No ASCII to copy", "warning")
            else:
                self.root.clipboard_clear()
                self.root.clipboard_append(cleaned_content)
                self.root.update()
                self.status_var.set("Copied to clipboard!")
                self.show_custom_message("Copied!", "success")
        except Exception as e:
            logger.error(f"Copy error: {e}")
            self.show_custom_message(f"Error: {str(e)}", "error")
    
    def reset_settings(self):
        self.max_width_var.set(25)
        self.max_height_var.set(30)
        self.symbol_limit_var.set(6000)
        self.brightness_var.set(100)
        self.contrast_var.set(100)
        self.symbol_var.set(self.ASCII_SETS['block'])
        self.simplify_colors_var.set(False)
        self.invert_colors_var.set(False)
        self.show_custom_message("Settings reset!", "info")
        if self.last_image:
            self.process_image_thread(self.last_image.copy())
    
    def open_crop_tool(self):
        if self.processing or self.last_image is None:
            self.show_custom_message("No image loaded", "warning")
            return
        if self.crop_window and self.crop_window.winfo_exists():
            self.crop_window.focus()
            return
        self.crop_window = Toplevel(self.root)
        self.crop_window.title("Crop Image")
        self.crop_window.geometry("800x600")
        theme = self.THEMES['dark' if self.dark_mode_var.get() else 'light']
        self.crop_window.configure(bg=theme['bg'])
        
        title_frame = Frame(self.crop_window, bg=theme['bg'])
        title_frame.pack(fill="x", padx=10, pady=5)
        Label(title_frame, text="Select area to crop", font=("Arial", 14, "bold"), 
              bg=theme['bg'], fg=theme['fg']).pack(side="left")
        Label(title_frame, text="Click & drag | ESC - cancel", font=("Arial", 9), 
              bg=theme['bg'], fg=theme['fg']).pack(side="right")
        
        button_frame = Frame(self.crop_window, bg=theme['bg'])
        button_frame.pack(fill="x", padx=10, pady=5)
        Button(button_frame, text="Crop & Process", command=self.apply_crop, 
               bg=theme['button_bg'], fg=theme['button_fg']).pack(side="left", padx=5)
        Button(button_frame, text="Reset", command=self.reset_crop, 
               bg=theme['button_bg'], fg=theme['button_fg']).pack(side="left", padx=5)
        Button(button_frame, text="Cancel", command=self.close_crop_tool, 
               bg=theme['button_bg'], fg=theme['button_fg']).pack(side="right", padx=5)
        
        canvas_frame = Frame(self.crop_window, bg=theme['bg'])
        canvas_frame.pack(fill="both", expand=True, padx=10, pady=5)
        
        h_scroll = Scrollbar(canvas_frame, orient=HORIZONTAL)
        h_scroll.pack(side="bottom", fill="x")
        v_scroll = Scrollbar(canvas_frame, orient=VERTICAL)
        v_scroll.pack(side="right", fill="y")
        
        self.crop_canvas = Canvas(canvas_frame, xscrollcommand=h_scroll.set, 
                                 yscrollcommand=v_scroll.set, bg=theme['text_bg'])
        self.crop_canvas.pack(side="left", fill="both", expand=True)
        h_scroll.config(command=self.crop_canvas.xview)
        v_scroll.config(command=self.crop_canvas.yview)
        
        self.load_crop_image()
        self.crop_canvas.bind("<Button-1>", self.start_crop_selection)
        self.crop_canvas.bind("<B1-Motion>", self.update_crop_selection)
        self.crop_canvas.bind("<ButtonRelease-1>", self.end_crop_selection)
        self.crop_window.bind("<Escape>", lambda e: self.close_crop_tool())
        self.crop_window.bind("<Return>", lambda e: self.apply_crop())
        self.crop_window.focus()
        
        self.crop_rect = None
        self.crop_selection = None
        self.crop_start_x = 0
        self.crop_start_y = 0
    
    def load_crop_image(self):
        if self.last_image is None: return
        self.crop_image = self.last_image.copy()
        display_image = self.crop_image.copy()
        max_display_w, max_display_h = 1200, 800
        w, h = display_image.size
        if w > max_display_w or h > max_display_h:
            aspect = min(max_display_w / w, max_display_h / h)
            new_w, new_h = int(w * aspect), int(h * aspect)
            display_image = display_image.resize((new_w, new_h), Image.LANCZOS)
        self.crop_photo = ImageTk.PhotoImage(display_image)
        canvas_width = self.crop_canvas.winfo_width()
        canvas_height = self.crop_canvas.winfo_height()
        if canvas_width < 10 or canvas_height < 10:
            canvas_width, canvas_height = 800, 600
        x, y = canvas_width // 2, canvas_height // 2
        self.crop_canvas.create_image(x, y, anchor="center", image=self.crop_photo)
        self.crop_canvas.configure(scrollregion=self.crop_canvas.bbox("all"))
    
    def start_crop_selection(self, event):
        self.crop_start_x = self.crop_canvas.canvasx(event.x)
        self.crop_start_y = self.crop_canvas.canvasy(event.y)
        if self.crop_rect: self.crop_canvas.delete(self.crop_rect)
    
    def update_crop_selection(self, event):
        if self.crop_rect: self.crop_canvas.delete(self.crop_rect)
        current_x = self.crop_canvas.canvasx(event.x)
        current_y = self.crop_canvas.canvasy(event.y)
        self.crop_rect = self.crop_canvas.create_rectangle(
            self.crop_start_x, self.crop_start_y, current_x, current_y,
            outline="red", width=2, fill="", stipple="gray25")
    
    def end_crop_selection(self, event):
        current_x = self.crop_canvas.canvasx(event.x)
        current_y = self.crop_canvas.canvasy(event.y)
        self.crop_selection = (min(self.crop_start_x, current_x), min(self.crop_start_y, current_y),
                              max(self.crop_start_x, current_x), max(self.crop_start_y, current_y))
    
    def reset_crop(self):
        if self.crop_rect:
            self.crop_canvas.delete(self.crop_rect)
            self.crop_rect = None
        self.crop_selection = None
        self.show_custom_message("Selection reset", "info")
    
    def apply_crop(self):
        if self.crop_selection is None:
            self.show_custom_message("Select area first", "warning")
            return
        try:
            x1, y1, x2, y2 = self.crop_selection
            if self.crop_photo:
                display_w, display_h = self.crop_photo.width(), self.crop_photo.height()
                original_w, original_h = self.crop_image.size
                scale_x, scale_y = original_w / display_w, original_h / display_h
                crop_x1 = max(0, min(int(x1 * scale_x), original_w))
                crop_y1 = max(0, min(int(y1 * scale_y), original_h))
                crop_x2 = max(0, min(int(x2 * scale_x), original_w))
                crop_y2 = max(0, min(int(y2 * scale_y), original_h))
                if crop_x2 - crop_x1 < 10 or crop_y2 - crop_y1 < 10:
                    self.show_custom_message("Area too small", "warning")
                    return
                cropped_image = self.crop_image.crop((crop_x1, crop_y1, crop_x2, crop_y2))
                self.close_crop_tool()
                self.process_image_thread(cropped_image)
                self.show_custom_message("Cropped & processed!", "success")
        except Exception as e:
            logger.error(f"Crop error: {e}")
            self.show_custom_message(f"Error: {str(e)}", "error")
    
    def close_crop_tool(self):
        if self.crop_window:
            self.crop_window.destroy()
            self.crop_window = None
            self.crop_canvas = None
            self.crop_image = None
            self.crop_photo = None
            self.crop_rect = None
            self.crop_selection = None
    
    def load_presets(self):
        """Load presets from file"""
        try:
            if os.path.exists(self.presets_file):
                with open(self.presets_file, 'r', encoding='utf-8') as f:
                    self.presets = json.load(f)
            else:
                self.presets = {}
        except Exception as e:
            logger.error(f"Failed to load presets: {e}")
            self.presets = {}

    def save_presets(self):
        """Save presets to file"""
        try:
            with open(self.presets_file, 'w', encoding='utf-8') as f:
                json.dump(self.presets, f, indent=2, ensure_ascii=False)
        except Exception as e:
            logger.error(f"Failed to save presets: {e}")

    def get_current_settings(self):
        """Get current settings as dictionary"""
        return {
            'max_width': self.max_width_var.get(),
            'max_height': self.max_height_var.get(),
            'symbol_limit': self.symbol_limit_var.get(),
            'brightness': self.brightness_var.get(),
            'contrast': self.contrast_var.get(),
            'symbol': self.symbol_var.get(),
            'simplify_colors': self.simplify_colors_var.get(),
            'invert_colors': self.invert_colors_var.get(),
            'dark_mode': self.dark_mode_var.get()
        }

    def apply_settings(self, settings):
        """Apply settings from dictionary"""
        try:
            self.max_width_var.set(settings.get('max_width', 25))
            self.max_height_var.set(settings.get('max_height', 30))
            self.symbol_limit_var.set(settings.get('symbol_limit', 6000))
            self.brightness_var.set(settings.get('brightness', 100))
            self.contrast_var.set(settings.get('contrast', 100))
            self.symbol_var.set(settings.get('symbol', self.ASCII_SETS['block']))
            self.simplify_colors_var.set(settings.get('simplify_colors', False))
            self.invert_colors_var.set(settings.get('invert_colors', False))
            if 'dark_mode' in settings:
                self.dark_mode_var.set(settings['dark_mode'])
                self.apply_theme()
        except Exception as e:
            logger.error(f"Failed to apply settings: {e}")

    def save_preset(self):
        """Save current settings as preset"""
        if self.processing: return

        preset_name = messagebox.askstring("Save Preset", "Enter preset name:")
        if not preset_name:
            return

        if preset_name in self.presets:
            if not messagebox.askyesno("Overwrite", f"Preset '{preset_name}' exists. Overwrite?"):
                return

        self.presets[preset_name] = self.get_current_settings()
        self.save_presets()
        self.show_custom_message(f"Preset '{preset_name}' saved!", "success")

    def load_preset(self):
        """Load preset settings"""
        if self.processing: return

        if not self.presets:
            self.show_custom_message("No presets available", "warning")
            return

        preset_window = Toplevel(self.root)
        preset_window.title("Load Preset")
        preset_window.geometry("300x400")
        preset_window.resizable(False, False)

        theme = self.THEMES['dark' if self.dark_mode_var.get() else 'light']
        preset_window.configure(bg=theme['bg'])

        Label(preset_window, text="Select Preset:", font=("Arial", 12, "bold"),
              bg=theme['bg'], fg=theme['fg']).pack(pady=10)

        listbox_frame = Frame(preset_window, bg=theme['bg'])
        listbox_frame.pack(fill="both", expand=True, padx=20, pady=10)

        scrollbar = Scrollbar(listbox_frame)
        scrollbar.pack(side="right", fill="y")

        preset_listbox = ttk.Treeview(listbox_frame, yscrollcommand=scrollbar.set, height=10)
        preset_listbox.pack(side="left", fill="both", expand=True)
        scrollbar.config(command=preset_listbox.yview)

        preset_listbox.heading('#0', text='Preset Name', anchor='w')

        for name in sorted(self.presets.keys()):
            preset_listbox.insert('', 'end', text=name)

        button_frame = Frame(preset_window, bg=theme['bg'])
        button_frame.pack(fill="x", padx=20, pady=10)

        def load_selected():
            selection = preset_listbox.selection()
            if not selection:
                messagebox.showwarning("No Selection", "Please select a preset")
                return

            preset_name = preset_listbox.item(selection[0])['text']
            self.apply_settings(self.presets[preset_name])
            preset_window.destroy()
            self.show_custom_message(f"Preset '{preset_name}' loaded!", "success")
            if self.last_image:
                self.process_image_thread(self.last_image.copy())

        def delete_selected():
            selection = preset_listbox.selection()
            if not selection:
                messagebox.showwarning("No Selection", "Please select a preset")
                return

            preset_name = preset_listbox.item(selection[0])['text']
            if messagebox.askyesno("Delete Preset", f"Delete preset '{preset_name}'?"):
                del self.presets[preset_name]
                self.save_presets()
                preset_listbox.delete(selection[0])
                self.show_custom_message(f"Preset '{preset_name}' deleted!", "info")

        Button(button_frame, text="Load", command=load_selected,
               bg=theme['button_bg'], fg=theme['button_fg']).pack(side="left", padx=5)
        Button(button_frame, text="Delete", command=delete_selected,
               bg=theme['button_bg'], fg=theme['button_fg']).pack(side="left", padx=5)
        Button(button_frame, text="Cancel", command=preset_window.destroy,
               bg=theme['button_bg'], fg=theme['button_fg']).pack(side="right", padx=5)

        preset_window.focus()

    def on_closing(self):
        if self.processing:
            if not messagebox.askokcancel("Exit", "Processing not finished. Exit?"): return
        self.root.destroy()

if __name__ == "__main__":
    try:
        root = Tk()
        app = ImageToAsciiConverter(root)
        root.mainloop()
    except Exception as e:
        logger.critical(f"Critical error: {e}")
        messagebox.showerror("Critical Error", f"Failed to start: {e}")