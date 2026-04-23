"""FontBox - Simple font manager for Windows."""

import customtkinter as ctk
import tkinter as tk
from tkinter import filedialog, messagebox
import os
import shutil
import ctypes
from ctypes import wintypes
import winreg
import threading
import requests
from pathlib import Path
from typing import List, Dict, Set
import math

# Constants
FONTS_FOLDER = Path(os.environ.get('WINDIR', 'C:\\Windows')) / 'Fonts'
USER_FONTS = Path(os.environ['LOCALAPPDATA']) / 'Microsoft' / 'Windows' / 'Fonts'
ADOBE_FONTS = Path('C:/Program Files/Common Files/Adobe/Fonts')
FONT_REG_PATH = r'SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts'

# Google Fonts API
GOOGLE_FONTS_API = "https://www.googleapis.com/webfonts/v1/webfonts?key=AIzaSyBJNs0ynBvG9zVKnFVPFx6J5VlhxBCxEdA&sort=popularity"

# Windows API
gdi32 = ctypes.WinDLL('gdi32', use_last_error=True)
user32 = ctypes.WinDLL('user32', use_last_error=True)
AddFontResourceW = gdi32.AddFontResourceW
AddFontResourceW.argtypes = [wintypes.LPCWSTR]
AddFontResourceW.restype = ctypes.c_int
SendMessageW = user32.SendMessageW
HWND_BROADCAST = 0xFFFF
WM_FONTCHANGE = 0x001D

# Colors
CARD_BG = '#1e1e2e'
CARD_HOVER = '#2a2a3e'
CARD_SELECTED = '#3d3d5c'
ACCENT = '#7c3aed'


class FontCard(ctk.CTkFrame):
    """A card displaying a single font."""

    def __init__(self, parent, font_name: str, font_file: str, on_select=None, **kwargs):
        super().__init__(parent, fg_color=CARD_BG, corner_radius=10, **kwargs)

        self.font_name = font_name
        self.font_file = font_file
        self.selected = False
        self.on_select = on_select

        self.configure(width=180, height=140)
        self.pack_propagate(False)

        # Preview text
        try:
            preview_font = (font_name, 22)
            self.preview = ctk.CTkLabel(self, text="Foxy", font=preview_font, text_color='#ffffff')
        except:
            self.preview = ctk.CTkLabel(self, text="Foxy", font=('Segoe UI', 22), text_color='#666666')
        self.preview.pack(pady=(18, 8))

        # Font name
        display_name = font_name[:20] + '..' if len(font_name) > 20 else font_name
        self.name_label = ctk.CTkLabel(self, text=display_name, font=('Segoe UI', 11, 'bold'))
        self.name_label.pack()

        # Category/file hint
        ext = Path(font_file).suffix.upper() if font_file else ''
        self.type_label = ctk.CTkLabel(self, text=ext, font=('Segoe UI', 9), text_color='#666666')
        self.type_label.pack(pady=(2, 10))

        # Selection checkbox
        self.check_var = ctk.BooleanVar(value=False)
        self.checkbox = ctk.CTkCheckBox(self, text="", variable=self.check_var, width=20,
                                         command=self._on_check, checkbox_width=18, checkbox_height=18)
        self.checkbox.place(x=8, y=8)

        # Bind hover
        self.bind('<Enter>', self._on_enter)
        self.bind('<Leave>', self._on_leave)
        self.bind('<Button-1>', self._on_click)
        for child in self.winfo_children():
            child.bind('<Button-1>', self._on_click)

    def _on_enter(self, e):
        if not self.selected:
            self.configure(fg_color=CARD_HOVER)

    def _on_leave(self, e):
        if not self.selected:
            self.configure(fg_color=CARD_BG)

    def _on_click(self, e):
        self.check_var.set(not self.check_var.get())
        self._on_check()

    def _on_check(self):
        self.selected = self.check_var.get()
        self.configure(fg_color=CARD_SELECTED if self.selected else CARD_BG)
        if self.on_select:
            self.on_select(self)


class FontBox(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("FontBox")
        self.geometry("1050x700")
        self.minsize(800, 550)

        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        self.installed_fonts: List[tuple] = []
        self.google_fonts: List[Dict] = []
        self.selected_cards: Set[FontCard] = set()

        self._build_ui()
        self._load_installed_fonts()

    def _build_ui(self):
        """Build the UI."""
        # Header
        header = ctk.CTkFrame(self, fg_color='transparent')
        header.pack(fill='x', padx=15, pady=15)

        ctk.CTkLabel(header, text="FontBox", font=('Segoe UI', 24, 'bold')).pack(side='left')

        # Action buttons
        btn_frame = ctk.CTkFrame(header, fg_color='transparent')
        btn_frame.pack(side='right')

        self.export_menu_btn = ctk.CTkButton(btn_frame, text="Export Selected", width=120,
                                              fg_color=ACCENT, command=self._show_export_menu)
        self.export_menu_btn.pack(side='left', padx=5)

        ctk.CTkButton(btn_frame, text="Install Fonts", width=100, command=self._browse_fonts).pack(side='left', padx=5)
        ctk.CTkButton(btn_frame, text="Refresh", width=80, command=self._load_installed_fonts).pack(side='left', padx=5)

        # Tabs
        self.tabs = ctk.CTkTabview(self, fg_color='#1a1a1a')
        self.tabs.pack(fill='both', expand=True, padx=15, pady=(0, 15))

        self.tab_installed = self.tabs.add("Installed")
        self.tab_google = self.tabs.add("Google Fonts")

        self._build_installed_tab()
        self._build_google_tab()

        # Status bar
        self.status = ctk.CTkLabel(self, text="", font=('Segoe UI', 10), text_color='#888888')
        self.status.pack(pady=(0, 10))

    def _build_installed_tab(self):
        """Build installed fonts tab."""
        # Search bar
        search_frame = ctk.CTkFrame(self.tab_installed, fg_color='transparent')
        search_frame.pack(fill='x', pady=(10, 15))

        self.search_var = ctk.StringVar()
        self.search_var.trace('w', lambda *a: self._filter_installed())
        search = ctk.CTkEntry(search_frame, textvariable=self.search_var, width=300,
                              placeholder_text="Search fonts...")
        search.pack(side='left')

        self.select_all_var = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(search_frame, text="Select All", variable=self.select_all_var,
                        command=self._toggle_select_all).pack(side='left', padx=20)

        self.count_label = ctk.CTkLabel(search_frame, text="", text_color='#888888')
        self.count_label.pack(side='right')

        # Grid container
        self.grid_scroll = ctk.CTkScrollableFrame(self.tab_installed, fg_color='transparent')
        self.grid_scroll.pack(fill='both', expand=True)

    def _build_google_tab(self):
        """Build Google Fonts tab."""
        # Controls
        ctrl = ctk.CTkFrame(self.tab_google, fg_color='transparent')
        ctrl.pack(fill='x', pady=(10, 15))

        self.gf_load_btn = ctk.CTkButton(ctrl, text="Load Google Fonts", command=self._load_google_fonts)
        self.gf_load_btn.pack(side='left')

        self.gf_search_var = ctk.StringVar()
        self.gf_search_var.trace('w', lambda *a: self._filter_google())
        ctk.CTkEntry(ctrl, textvariable=self.gf_search_var, width=300,
                     placeholder_text="Search Google Fonts...").pack(side='left', padx=20)

        # Grid
        self.gf_scroll = ctk.CTkScrollableFrame(self.tab_google, fg_color='transparent')
        self.gf_scroll.pack(fill='both', expand=True)

        ctk.CTkLabel(self.gf_scroll, text="Click 'Load Google Fonts' to browse popular fonts",
                     text_color='#666666').pack(pady=50)

    def _load_installed_fonts(self):
        """Load installed fonts."""
        self.installed_fonts = []
        self.selected_cards.clear()

        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, FONT_REG_PATH) as key:
                i = 0
                while True:
                    try:
                        name, value, _ = winreg.EnumValue(key, i)
                        clean = name.replace(' (TrueType)', '').replace(' (OpenType)', '')
                        self.installed_fonts.append((clean, value))
                        i += 1
                    except OSError:
                        break
        except Exception as e:
            self._set_status(f"Error: {e}")

        self.installed_fonts.sort(key=lambda x: x[0].lower())
        self._display_installed()

    def _display_installed(self, fonts=None):
        """Display fonts in grid."""
        for w in self.grid_scroll.winfo_children():
            w.destroy()

        fonts = fonts or self.installed_fonts
        self.count_label.configure(text=f"{len(fonts)} fonts")

        # Create grid
        cols = 5
        for i, (name, file) in enumerate(fonts[:150]):  # Limit for performance
            row, col = divmod(i, cols)
            card = FontCard(self.grid_scroll, name, file, on_select=self._on_card_select)
            card.grid(row=row, column=col, padx=8, pady=8, sticky='nsew')

        # Configure grid weights
        for c in range(cols):
            self.grid_scroll.grid_columnconfigure(c, weight=1)

    def _filter_installed(self):
        """Filter by search."""
        q = self.search_var.get().lower()
        if q:
            filtered = [(n, f) for n, f in self.installed_fonts if q in n.lower()]
        else:
            filtered = self.installed_fonts
        self._display_installed(filtered)

    def _toggle_select_all(self):
        """Select/deselect all visible cards."""
        select = self.select_all_var.get()
        for card in self.grid_scroll.winfo_children():
            if isinstance(card, FontCard):
                card.check_var.set(select)
                card.selected = select
                card.configure(fg_color=CARD_SELECTED if select else CARD_BG)
                if select:
                    self.selected_cards.add(card)
                else:
                    self.selected_cards.discard(card)
        self._update_status()

    def _on_card_select(self, card: FontCard):
        """Handle card selection."""
        if card.selected:
            self.selected_cards.add(card)
        else:
            self.selected_cards.discard(card)
        self._update_status()

    def _update_status(self):
        """Update status bar."""
        n = len(self.selected_cards)
        if n:
            self._set_status(f"{n} font(s) selected")
        else:
            self._set_status("")

    def _set_status(self, msg: str):
        """Set status message."""
        self.status.configure(text=msg)

    def _load_google_fonts(self):
        """Load from Google Fonts API."""
        self.gf_load_btn.configure(state='disabled', text='Loading...')

        def fetch():
            try:
                resp = requests.get(GOOGLE_FONTS_API, timeout=15)
                self.google_fonts = resp.json().get('items', [])[:150]
                self.after(0, self._display_google)
            except Exception as e:
                self.after(0, lambda: messagebox.showerror("Error", str(e)))
            finally:
                self.after(0, lambda: self.gf_load_btn.configure(state='normal', text='Load Google Fonts'))

        threading.Thread(target=fetch, daemon=True).start()

    def _display_google(self, fonts=None):
        """Display Google Fonts in grid."""
        for w in self.gf_scroll.winfo_children():
            w.destroy()

        fonts = fonts or self.google_fonts
        cols = 5

        for i, font in enumerate(fonts):
            row, col = divmod(i, cols)
            card = self._create_gf_card(font)
            card.grid(row=row, column=col, padx=8, pady=8, sticky='nsew')

        for c in range(cols):
            self.gf_scroll.grid_columnconfigure(c, weight=1)

    def _create_gf_card(self, font: Dict):
        """Create a Google Font card."""
        frame = ctk.CTkFrame(self.gf_scroll, fg_color=CARD_BG, corner_radius=10, width=180, height=150)
        frame.pack_propagate(False)

        name = font.get('family', 'Unknown')
        category = font.get('category', '')
        variants = len(font.get('variants', []))

        # Preview
        ctk.CTkLabel(frame, text="Foxy", font=('Segoe UI', 22), text_color='#888888').pack(pady=(12, 5))

        # Name
        display = name[:18] + '..' if len(name) > 18 else name
        ctk.CTkLabel(frame, text=display, font=('Segoe UI', 11, 'bold')).pack()

        # Info
        ctk.CTkLabel(frame, text=f"{category} · {variants} styles",
                     font=('Segoe UI', 9), text_color='#666666').pack(pady=(2, 8))

        # Download button
        btn = ctk.CTkButton(frame, text="Install", width=70, height=26,
                            command=lambda f=font: self._download_gf(f))
        btn.pack()

        return frame

    def _filter_google(self):
        """Filter Google Fonts."""
        q = self.gf_search_var.get().lower()
        if q:
            filtered = [f for f in self.google_fonts if q in f.get('family', '').lower()]
        else:
            filtered = self.google_fonts
        self._display_google(filtered)

    def _download_gf(self, font: Dict):
        """Download and install a Google Font."""
        family = font.get('family', 'Unknown')
        files = font.get('files', {})

        if not files:
            return

        self._set_status(f"Downloading {family}...")

        def download():
            try:
                for variant, url in files.items():
                    resp = requests.get(url, timeout=30)
                    if resp.status_code == 200:
                        ext = '.ttf'
                        filename = f"{family}-{variant}{ext}".replace(' ', '')
                        temp = Path(os.environ['TEMP']) / filename
                        temp.write_bytes(resp.content)
                        self.after(0, lambda p=temp: self._install_font(p))

                self.after(0, lambda: self._set_status(f"Installed {family}"))
                self.after(0, self._load_installed_fonts)
            except Exception as e:
                self.after(0, lambda: self._set_status(f"Error: {e}"))

        threading.Thread(target=download, daemon=True).start()

    def _browse_fonts(self):
        """Browse for font files to install."""
        files = filedialog.askopenfilenames(
            title="Select Fonts",
            filetypes=[("Font Files", "*.ttf *.otf *.woff"), ("All", "*.*")]
        )
        for f in files:
            self._install_font(Path(f))
        if files:
            self._load_installed_fonts()

    def _install_font(self, path: Path):
        """Install a font."""
        if not path.exists():
            return

        try:
            # Try system install
            dest = FONTS_FOLDER / path.name
            shutil.copy2(path, dest)

            font_name = path.stem + " (TrueType)"
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, FONT_REG_PATH, 0, winreg.KEY_SET_VALUE) as key:
                winreg.SetValueEx(key, font_name, 0, winreg.REG_SZ, path.name)

            AddFontResourceW(str(dest))
            SendMessageW(HWND_BROADCAST, WM_FONTCHANGE, 0, 0)
            self._set_status(f"Installed: {path.name}")

        except PermissionError:
            # User install
            try:
                USER_FONTS.mkdir(parents=True, exist_ok=True)
                dest = USER_FONTS / path.name
                shutil.copy2(path, dest)

                font_name = path.stem + " (TrueType)"
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, FONT_REG_PATH, 0, winreg.KEY_SET_VALUE) as key:
                    winreg.SetValueEx(key, font_name, 0, winreg.REG_SZ, str(dest))

                AddFontResourceW(str(dest))
                SendMessageW(HWND_BROADCAST, WM_FONTCHANGE, 0, 0)
                self._set_status(f"Installed (user): {path.name}")
            except Exception as e:
                self._set_status(f"Error: {e}")

    def _show_export_menu(self):
        """Show export options."""
        if not self.selected_cards:
            messagebox.showinfo("Export", "Select fonts first (click cards or use Select All)")
            return

        dialog = ExportDialog(self, self.selected_cards)
        dialog.grab_set()


class ExportDialog(ctk.CTkToplevel):
    """Export fonts to apps dialog."""

    def __init__(self, parent, selected_cards: Set[FontCard]):
        super().__init__(parent)

        self.title("Export Fonts")
        self.geometry("450x350")
        self.resizable(False, False)

        self.selected = selected_cards
        self.parent = parent

        self._build_ui()

    def _build_ui(self):
        ctk.CTkLabel(self, text="Export Fonts", font=('Segoe UI', 18, 'bold')).pack(pady=20)

        count = len(self.selected)
        ctk.CTkLabel(self, text=f"{count} font(s) selected", text_color='#888888').pack()

        # Export options
        options = ctk.CTkFrame(self, fg_color='transparent')
        options.pack(fill='x', padx=30, pady=30)

        # Adobe
        adobe_frame = ctk.CTkFrame(options, fg_color='#2a2a2a', corner_radius=10)
        adobe_frame.pack(fill='x', pady=8)

        ctk.CTkLabel(adobe_frame, text="Adobe Creative Cloud", font=('Segoe UI', 12, 'bold')).pack(anchor='w', padx=15, pady=(12, 2))
        ctk.CTkLabel(adobe_frame, text="Photoshop, Illustrator, InDesign, etc.",
                     text_color='#888888', font=('Segoe UI', 10)).pack(anchor='w', padx=15)
        ctk.CTkButton(adobe_frame, text="Export to Adobe", width=130, fg_color=ACCENT,
                      command=self._export_adobe).pack(anchor='e', padx=15, pady=12)

        # Custom folder
        custom_frame = ctk.CTkFrame(options, fg_color='#2a2a2a', corner_radius=10)
        custom_frame.pack(fill='x', pady=8)

        ctk.CTkLabel(custom_frame, text="Custom Folder", font=('Segoe UI', 12, 'bold')).pack(anchor='w', padx=15, pady=(12, 2))
        ctk.CTkLabel(custom_frame, text="Export to any location (for backup or sharing)",
                     text_color='#888888', font=('Segoe UI', 10)).pack(anchor='w', padx=15)
        ctk.CTkButton(custom_frame, text="Choose Folder...", width=130,
                      command=self._export_custom).pack(anchor='e', padx=15, pady=12)

        # Close
        ctk.CTkButton(self, text="Close", width=100, fg_color='transparent', border_width=1,
                      command=self.destroy).pack(pady=10)

    def _get_font_paths(self) -> List[Path]:
        """Get paths to selected font files."""
        paths = []
        for card in self.selected:
            # Try to find the actual file
            filename = card.font_file
            if filename:
                # Check system fonts
                sys_path = FONTS_FOLDER / filename
                if sys_path.exists():
                    paths.append(sys_path)
                    continue

                # Check user fonts
                user_path = USER_FONTS / filename
                if user_path.exists():
                    paths.append(user_path)
                    continue

                # Check if it's a full path
                if Path(filename).exists():
                    paths.append(Path(filename))

        return paths

    def _export_adobe(self):
        """Export to Adobe fonts folder."""
        # Adobe folder
        adobe_path = ADOBE_FONTS

        if not adobe_path.exists():
            # Try alternate location
            adobe_path = Path(os.environ.get('APPDATA', '')) / 'Adobe' / 'Fonts'

        try:
            adobe_path.mkdir(parents=True, exist_ok=True)
        except Exception:
            messagebox.showerror("Error", f"Cannot create Adobe fonts folder:\n{adobe_path}")
            return

        paths = self._get_font_paths()
        if not paths:
            messagebox.showwarning("Warning", "Could not locate font files")
            return

        copied = 0
        for p in paths:
            try:
                dest = adobe_path / p.name
                if not dest.exists():
                    shutil.copy2(p, dest)
                copied += 1
            except Exception:
                pass

        messagebox.showinfo("Done", f"Exported {copied} font(s) to:\n{adobe_path}\n\nRestart Adobe apps to see them.")
        self.destroy()

    def _export_custom(self):
        """Export to custom folder."""
        folder = filedialog.askdirectory(title="Select Export Folder")
        if not folder:
            return

        paths = self._get_font_paths()
        if not paths:
            messagebox.showwarning("Warning", "Could not locate font files")
            return

        copied = 0
        for p in paths:
            try:
                shutil.copy2(p, Path(folder) / p.name)
                copied += 1
            except Exception:
                pass

        messagebox.showinfo("Done", f"Exported {copied} font(s) to:\n{folder}")
        self.destroy()


if __name__ == "__main__":
    app = FontBox()
    app.mainloop()
