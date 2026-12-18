import os
from pathlib import Path

PACKAGE = Path(__file__).resolve().parent
PACKAGED = (PACKAGE/'resources').is_dir()
RESOURCES = PACKAGE/'resources' if PACKAGED else PACKAGE.parent
HOME = Path(os.getenv('INSTAPILOT_HOME',str(Path.home()/'.instapilot' if PACKAGED or os.getenv('INSTAPILOT_BUNDLE') else PACKAGE.parent))).expanduser().resolve()
