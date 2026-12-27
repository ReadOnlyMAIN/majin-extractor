"""Dark jade and ivory theme shared by every page."""

from pathlib import Path

from PySide6.QtGui import QColor, QPalette

ASSETS = Path(__file__).resolve().parent / "assets"
BACKGROUND = "#0f1b1d"
SURFACE = "#16282b"
FIELD = "#0c1618"
BORDER = "#2a4448"
TEXT = "#f1e8d0"
MUTED = "#9bb3ae"
JADE = "#2f9e8f"
GOLD = "#d6b25e"

STYLE = f"""
QWidget {{ font-size: 13px; }}
QLabel#title {{ font-size: 22px; font-weight: 600; }}
QLabel#heading {{ font-size: 14px; font-weight: 600; color: {GOLD}; }}
QLabel#muted {{ color: {MUTED}; }}
QLabel#problem {{ color: #ffb4a2; }}
QFrame#card {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 10px; }}
QFrame#rail {{ background: #0a1416; border-right: 1px solid {BORDER}; }}
QPushButton {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 6px; padding: 6px 14px; }}
QPushButton:hover {{ border-color: {JADE}; }}
QPushButton:focus {{ border-color: {GOLD}; }}
QPushButton:disabled {{ color: #5f7773; }}
QPushButton#primary, QPushButton#run {{ background: {JADE}; border-color: {JADE}; color: #06110f;
    font-weight: 700; padding: 10px 24px; }}
QPushButton#primary:hover, QPushButton#run:hover {{ background: #3fb8a7; }}
QPushButton#primary:disabled, QPushButton#run:disabled {{ background: {BORDER}; border-color: {BORDER};
    color: {MUTED}; }}
QPushButton#nav {{ text-align: left; border: none; background: transparent; padding: 10px 14px; }}
QPushButton#nav:checked {{ background: {SURFACE}; color: {GOLD}; font-weight: 600; }}
QPushButton#format {{ text-align: left; padding: 0; }}
QPushButton#format:checked {{ border: 2px solid {GOLD}; background: #1d3437; }}
QLineEdit, QComboBox, QPlainTextEdit {{ background: {FIELD}; border: 1px solid {BORDER}; border-radius: 6px;
    padding: 4px 8px; selection-background-color: {JADE}; }}
QLineEdit, QComboBox {{ min-height: 24px; }}
QLineEdit:focus, QComboBox:focus {{ border-color: {GOLD}; }}
QTreeWidget, QListWidget {{ background: {FIELD}; border: 1px solid {BORDER}; border-radius: 8px; padding: 4px; }}
QTreeWidget::item, QListWidget::item {{ padding: 5px 2px; }}
QTreeWidget::item:selected, QListWidget::item:selected {{ background: #23464a; color: {TEXT}; }}
QHeaderView::section {{ background: {FIELD}; color: {MUTED}; border: none; padding: 4px; }}
QProgressBar {{ background: {FIELD}; border: 1px solid {BORDER}; border-radius: 6px; text-align: center;
    min-height: 20px; }}
QProgressBar::chunk {{ background: {JADE}; border-radius: 5px; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 0; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 0; }}
QScrollBar::handle {{ background: {BORDER}; border-radius: 5px; min-height: 28px; min-width: 28px; }}
QScrollBar::handle:hover {{ background: {JADE}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
QScrollArea {{ background: transparent; border: none; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}
QCheckBox::indicator, QTreeWidget::indicator {{ width: 14px; height: 14px; border: 1px solid {MUTED};
    border-radius: 3px; background: {FIELD}; }}
QCheckBox::indicator:checked, QTreeWidget::indicator:checked {{ background: {JADE}; border-color: {JADE};
    image: url("{(ASSETS / "check.svg").as_posix()}"); }}
"""


def apply(app):
    app.setStyle("Fusion")
    palette = QPalette()
    for role, color in (
        (QPalette.Window, BACKGROUND), (QPalette.WindowText, TEXT), (QPalette.Base, FIELD),
        (QPalette.AlternateBase, SURFACE), (QPalette.Text, TEXT), (QPalette.Button, SURFACE),
        (QPalette.ButtonText, TEXT), (QPalette.Highlight, JADE), (QPalette.HighlightedText, "#06110f"),
        (QPalette.PlaceholderText, MUTED), (QPalette.ToolTipBase, SURFACE), (QPalette.ToolTipText, TEXT),
        (QPalette.Link, GOLD),
    ):
        palette.setColor(role, QColor(color))
    app.setPalette(palette)
    app.setStyleSheet(STYLE)
