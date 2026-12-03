"""Startpunkt fuer den Build als .exe (PyInstaller). Aus dem Quellcode: python -m rechtschreibung"""

import sys

from rechtschreibung.app import main

sys.exit(main())
