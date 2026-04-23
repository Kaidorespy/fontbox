# FontBox

![Status](https://img.shields.io/badge/status-untested-yellow)
![Platform](https://img.shields.io/badge/platform-Windows-blue)
![License](https://img.shields.io/badge/license-MIT-green)

Simple font manager for Windows. Browse installed fonts, download from Google Fonts, export to Adobe apps.

## What It Does

- **Browse installed fonts** - Grid of cards showing font preview, name, and type
- **Search** - Filter by name
- **Google Fonts** - Browse and install popular fonts directly
- **Export to Adobe** - Copy selected fonts to Adobe's font folder
- **Batch export** - Select multiple fonts and export to any folder

## Features

### Installed Fonts Tab
- Reads from Windows registry (HKLM and HKCU font keys)
- Preview text ("Foxy") rendered in each font
- Select multiple fonts via checkboxes
- Select All toggle

### Google Fonts Tab
- Fetches from Google Fonts API (top 150 by popularity)
- One-click install
- Shows category and number of styles

### Export Options
- **Adobe Creative Cloud** - Copies to Adobe's fonts folder. Restart Photoshop/Illustrator to see them.
- **Custom Folder** - Export anywhere for backup or sharing

## Installation

```bash
pip install customtkinter requests pillow
python main.py
```

## Status

**Never tested**

The code looks complete, but it's never been run. Font installation uses Windows APIs (`AddFontResourceW`, registry writes) which may require admin privileges for system-wide install. User-level install fallback exists.

### Needs Testing
- [ ] Does font preview actually work?
- [ ] Does Google Fonts download/install work?
- [ ] Does Adobe export work?
- [ ] Admin vs user install behavior

## Requirements

- Windows
- Python 3.8+
- `customtkinter`
- `requests`
- `pillow`

## License

MIT
