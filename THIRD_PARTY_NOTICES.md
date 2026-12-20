# Third-party notices

The Windows build bundles these third-party components:

- **Vosk API**, Copyright Alpha Cephei Inc., Apache License 2.0: https://github.com/alphacep/vosk-api
- **vosk-model-small-en-us-0.15**, Copyright 2020 Alpha Cephei Inc., Apache License 2.0. Model listing and download: https://alphacephei.com/vosk/models
- **Pillow**, HPND license: https://github.com/python-pillow/Pillow/blob/main/LICENSE
- **pystray**, GNU Lesser General Public License v3.0: https://github.com/moses-palmer/pystray/blob/master/COPYING
- **edge-tts**, GNU Lesser General Public License v3.0: https://github.com/rany2/edge-tts
- **pygame**, GNU Lesser General Public License: https://github.com/pygame/pygame
- **PyInstaller**, GPL with the bootloader exception: https://github.com/pyinstaller/pyinstaller/blob/develop/COPYING.txt
- Python and Tcl/Tk are distributed under their respective licenses; see https://docs.python.org/3/license.html.

The build script verifies the SHA-256 digest of the Vosk model archive before extracting it. Source notices and model README are bundled with the application.
