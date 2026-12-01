"""Patch the user's hand-edited v3 deck (python-pptx): replace slide 13 with four system-architecture slides,
rewrite the RAGAS metric table on slide 15, drop slide 16. Usage: python build_v4.py v3.pptx out.pptx
The layout helpers (new_slide ... footnote) are pasted in from build3.py by the build command in README.md.
"""
import copy
import re
import sys

from lxml import etree
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

SRC, OUT = sys.argv[1], sys.argv[2]

DARK = RGBColor(0x3F, 0x42, 0x52)
TEXT = RGBColor(0x33, 0x33, 0x33)
MUTED = RGBColor(0x7A, 0x7D, 0x8C)
YELLOW = RGBColor(0xF1, 0xC2, 0x32)
YELLOW_SOFT = RGBColor(0xFD, 0xF3, 0xD2)
RED = RGBColor(0xC0, 0x39, 0x2B)
GREEN = RGBColor(0x2E, 0x7D, 0x5B)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
LINE = RGBColor(0xD5, 0xD7, 0xDE)
ROW_ALT = RGBColor(0xF6, 0xF6, 0xF8)
FONT = "Arial"

prs = Presentation(SRC)
slides = list(prs.slides)
TITLE0 = "評估指標 1：ASR"
TEMPLATE = next(sl for sl in slides if any(sh.has_text_frame and sh.text_frame.text.strip() == TITLE0 for sh in sl.shapes))
T_TITLE = next(sh for sh in TEMPLATE.shapes if sh.has_text_frame and sh.text_frame.text.strip() == TITLE0)
T_LINE = next(sh for sh in TEMPLATE.shapes if sh.shape_type == 9)
T_NUM = next(sh for sh in TEMPLATE.shapes if sh.is_placeholder and sh.placeholder_format.idx == 12)

