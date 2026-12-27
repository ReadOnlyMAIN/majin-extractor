"""Guided export: choose the game, tick resources, pick a format, extract."""

from pathlib import Path

from PySide6.QtCore import Qt, QThreadPool, QUrl
from PySide6.QtGui import QDesktopServices, QPixmap, QTextCursor
from PySide6.QtWidgets import (
    QButtonGroup, QCheckBox, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QHeaderView,
    QLabel, QLineEdit, QListWidget, QListWidgetItem, QPlainTextEdit, QProgressBar,
    QPushButton, QScrollArea, QSizePolicy, QSplitter, QStackedWidget, QTreeWidget, QTreeWidgetItem,
    QVBoxLayout, QWidget,
)

from ..export.game import CATEGORIES, find_kb, scan
from ..export.job import PROGRESS
from ..export.targets import discover
from .catalog import ROOT
from .preview import PreviewSignals, PreviewTask
from .runner import Runner
from .theme import ASSETS


def label(text="", name="", wrap=False):
    widget = QLabel(text)
    widget.setObjectName(name)
    widget.setWordWrap(wrap)
    return widget


def button(text, action, name=""):
    widget = QPushButton(text)
    widget.setObjectName(name)
    widget.setCursor(Qt.PointingHandCursor)
    widget.clicked.connect(lambda _checked=False: action())
    return widget


def scrollable(widget):
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setFrameShape(QFrame.NoFrame)
    area.setWidget(widget)
    return area


def megabytes(size):
    return f"{size / 1e9:.1f} GB" if size >= 1e9 else f"{size / 1e6:.1f} MB"


class ExportPage(QWidget):
    def __init__(self, settings, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.targets = discover()
        self.kb = None
        self.resources = []
        self.selected = set()
        self.previews = {}
        self.signals = PreviewSignals()
        self.signals.ready.connect(self.show_thumbnails)
        self.runner = Runner(self)
        self.runner.text.connect(self.read_output)
        self.runner.done.connect(self.finished)
        self.buffer = ""
        self.destination = ""

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        self.stack = QStackedWidget()
        layout.addWidget(self.stack)
        self.stack.addWidget(self.build_welcome())
        self.stack.addWidget(self.build_main())

        saved = settings.value("game", "")
        for candidate in (saved, str(ROOT / "game_files/package"), str(ROOT / "game_files")):
            if candidate and self.load_game(candidate):
                break

    # Welcome screen -----------------------------------------------------

    def build_welcome(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addStretch()
        art = QLabel()
        art.setPixmap(QPixmap(str(ASSETS / "welcome.jpg")).scaled(
            420, 280, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        for widget in (
            art,
            label("Get the resources of Majin and the Forsaken Kingdom", "title"),
            label("Choose the folder of your own PS3 game dump, the one containing PS3_GAME. "
                  "An .iso or .7z file must be unpacked first.", "muted"),
        ):
            layout.addWidget(widget, 0, Qt.AlignHCenter)
        layout.addSpacing(8)
        layout.addWidget(button("Choose game folder…", self.choose_game, "primary"), 0, Qt.AlignHCenter)
        self.welcome_error = label("", "problem")
        layout.addWidget(self.welcome_error, 0, Qt.AlignHCenter)
        layout.addStretch()
        return scrollable(page)

    # Main screen --------------------------------------------------------

    def build_main(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        header = QHBoxLayout()
        header.addWidget(label("1 · Game", "heading"))
        self.game_label = label("", "muted")
        self.game_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        # A long path must not widen the window.
        self.game_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        header.addWidget(self.game_label, 1)
        self.change_game = button("Change…", self.choose_game)
        header.addWidget(self.change_game)
        layout.addLayout(header)

        layout.addWidget(label("2 · Choose what to extract", "heading"))
        self.browser = QSplitter()
        self.browser.setChildrenCollapsible(False)
        self.browser.setMinimumHeight(240)
        layout.addWidget(self.browser, 1)

        self.categories = QListWidget()
        self.categories.setMinimumWidth(160)
        self.categories.currentRowChanged.connect(lambda _row: self.fill_table())
        self.browser.addWidget(self.categories)

        middle = QWidget()
        column = QVBoxLayout(middle)
        column.setContentsMargins(0, 0, 0, 0)
        tools = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search: map513, chr300, music…")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(lambda _text: self.fill_table())
        tools.addWidget(self.search, 1)
        tools.addWidget(button("Tick all shown", lambda: self.tick_shown(True)))
        tools.addWidget(button("Untick all", self.clear_selection))
        column.addLayout(tools)
        self.table = QTreeWidget()
        self.table.setHeaderLabels(["Name", "Content", "Size"])
        self.table.setRootIsDecorated(False)
        self.table.setUniformRowHeights(True)
        self.table.header().setStretchLastSection(False)
        self.table.setColumnWidth(0, 200)
        self.table.header().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.header().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.table.itemChanged.connect(self.item_ticked)
        self.table.currentItemChanged.connect(lambda item, _previous: self.show_details(item))
        column.addWidget(self.table, 1)
        self.browser.addWidget(middle)

        side = QFrame()
        side.setObjectName("card")
        content = QWidget()
        details = QVBoxLayout(content)
        self.detail_title = label("", "heading", True)
        self.detail_text = label("Click a resource to preview its textures.", "muted", True)
        details.addWidget(self.detail_title)
        details.addWidget(self.detail_text)
        self.gallery = QGridLayout()
        details.addLayout(self.gallery)
        details.addStretch()
        frame = QVBoxLayout(side)
        frame.setContentsMargins(2, 2, 2, 2)
        preview = scrollable(content)
        preview.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        frame.addWidget(preview)
        side.setMinimumWidth(300)
        self.browser.addWidget(side)
        self.browser.setStretchFactor(1, 1)
        self.browser.setSizes([190, 560, 300])

        layout.addWidget(label("3 · Choose a format and a destination", "heading"))
        self.output = QWidget()
        output = QVBoxLayout(self.output)
        output.setContentsMargins(0, 0, 0, 0)
        cards = QHBoxLayout()
        self.formats = QButtonGroup(self)
        for target in self.targets.values():
            card = QPushButton()
            card.setObjectName("format")
            card.setCheckable(True)
            card.setCursor(Qt.PointingHandCursor)
            card.setMinimumHeight(94)
            card.setProperty("target", target.id)
            card.setAccessibleName(f"{target.title}. {target.summary}")
            inside = QVBoxLayout(card)
            for text, name in ((target.title, "heading"), (target.summary, "muted")):
                line = label(text, name, True)
                line.setAttribute(Qt.WA_TransparentForMouseEvents)
                inside.addWidget(line)
            self.formats.addButton(card)
            cards.addWidget(card, 1)
        output.addLayout(cards)

        row = QHBoxLayout()
        self.out_label = label()
        self.out_edit = QLineEdit()
        self.out_edit.textChanged.connect(self.destination_changed)
        row.addWidget(self.out_label)
        row.addWidget(self.out_edit, 1)
        row.addWidget(button("Browse…", self.choose_destination))
        output.addLayout(row)
        self.notice = label("", "muted", True)
        output.addWidget(self.notice)

        self.option_pages = QStackedWidget()
        self.option_readers = {}
        for target in self.targets.values():
            self.option_pages.addWidget(self.build_options(target))
        output.addWidget(self.option_pages)
        layout.addWidget(self.output)

        layout.addWidget(self.build_run_bar())
        self.formats.buttonClicked.connect(lambda card: self.select_target(card.property("target")))
        saved = self.settings.value("target", "open")
        self.select_target(saved if saved in self.targets else next(iter(self.targets)))
        return scrollable(page)

    def build_options(self, target):
        page = QWidget()
        layout = QHBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        readers = self.option_readers[target.id] = {}
        for option in target.options:
            if option.kind == "flag":
                box = QCheckBox(option.label)
                box.setChecked(option.default == "true")
                box.setToolTip(option.help)
                layout.addWidget(box)
                readers[option.key] = lambda box=box: "true" if box.isChecked() else "false"
            else:
                edit = QLineEdit(str(self.settings.value(f"option/{option.key}", "") or option.default))
                edit.setPlaceholderText("Not found: choose the program")
                edit.setAccessibleName(option.label)
                layout.addWidget(label(option.label))
                layout.addWidget(edit, 1)
                layout.addWidget(button("Browse…", lambda edit=edit: self.choose_program(edit)))
                readers[option.key] = edit.text
        layout.addStretch()
        return page

    def build_run_bar(self):
        bar = QFrame()
        bar.setObjectName("card")
        layout = QVBoxLayout(bar)
        row = QHBoxLayout()
        self.summary = label(wrap=True)
        row.addWidget(self.summary, 1)
        self.details_button = button("Show details", self.toggle_log)
        self.details_button.hide()
        self.open_button = button("Open folder", self.open_destination)
        self.open_button.hide()
        self.cancel_button = button("Cancel", self.runner.cancel)
        self.cancel_button.hide()
        self.extract_button = button("Extract", self.start, "primary")
        for widget in (self.details_button, self.open_button, self.cancel_button, self.extract_button):
            row.addWidget(widget)
        layout.addLayout(row)
        self.progress = QProgressBar()
        self.progress.hide()
        layout.addWidget(self.progress)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumBlockCount(5000)
        self.log.setMinimumHeight(180)
        self.log.hide()
        layout.addWidget(self.log)
        return bar

    # Game ---------------------------------------------------------------

    def choose_game(self):
        start = str(self.kb or Path.home())
        folder = QFileDialog.getExistingDirectory(self, "Choose the PS3 game folder", start)
        if folder and not self.load_game(folder):
            message = ("No game files were found there. Choose the unpacked dump containing "
                       "PS3_GAME (or its KB folder).")
            self.welcome_error.setText(message)
            self.summary.setText(message)

    def load_game(self, folder):
        kb = find_kb(Path(folder))
        if not kb:
            return False
        try:
            resources = scan(kb)
        except (OSError, ValueError) as error:
            self.welcome_error.setText(str(error))
            return False
        self.kb, self.resources = kb, resources
        self.selected.clear()
        self.previews.clear()
        self.settings.setValue("game", str(kb))
        self.game_label.setText(f"✓ {len(resources)} resources found in {kb}")
        self.categories.clear()
        for key, title in CATEGORIES.items():
            if any(item.category == key for item in resources):
                entry = QListWidgetItem(title)
                entry.setData(Qt.UserRole, key)
                self.categories.addItem(entry)
        self.categories.setCurrentRow(0)
        self.stack.setCurrentIndex(1)
        self.update_summary()
        return True

    # Selection ----------------------------------------------------------

    def shown(self):
        words = self.search.text().casefold().split()
        current = self.categories.currentItem()
        if words:
            return [item for item in self.resources if all(
                word in f"{item.id} {item.title} {item.detail} {CATEGORIES[item.category]}".casefold()
                for word in words)]
        return [item for item in self.resources
                if current and item.category == current.data(Qt.UserRole)]

    def fill_table(self):
        self.table.blockSignals(True)
        self.table.clear()
        for resource in self.shown():
            row = QTreeWidgetItem([resource.title, resource.detail, megabytes(resource.size)])
            row.setData(0, Qt.UserRole, resource)
            row.setToolTip(0, resource.id)
            row.setTextAlignment(2, Qt.AlignRight | Qt.AlignVCenter)
            row.setCheckState(0, Qt.Checked if resource.id in self.selected else Qt.Unchecked)
            self.table.addTopLevelItem(row)
        self.table.blockSignals(False)

    def item_ticked(self, item, column):
        if column == 0:
            resource = item.data(0, Qt.UserRole)
            if item.checkState(0) == Qt.Checked:
                self.selected.add(resource.id)
            else:
                self.selected.discard(resource.id)
            self.update_summary()

    def tick_shown(self, ticked):
        for index in range(self.table.topLevelItemCount()):
            self.table.topLevelItem(index).setCheckState(0, Qt.Checked if ticked else Qt.Unchecked)

    def clear_selection(self):
        self.selected.clear()
        self.fill_table()
        self.update_summary()

    def update_summary(self):
        chosen = [item for item in self.resources if item.id in self.selected]
        for row in range(self.categories.count()):
            entry = self.categories.item(row)
            key = entry.data(Qt.UserRole)
            count = sum(item.category == key for item in chosen)
            total = sum(item.category == key for item in self.resources)
            entry.setText(f"{CATEGORIES[key]}  ({count}/{total})" if count else f"{CATEGORIES[key]}  ({total})")
        self.summary.setText(
            f"{len(chosen)} selected · {megabytes(sum(item.size for item in chosen))} of game data. "
            "Converted files can be several times larger." if chosen
            else "Tick at least one resource above.")
        self.extract_button.setEnabled(bool(chosen) and not self.runner.busy)

    # Preview ------------------------------------------------------------

    def show_details(self, item):
        if not item:
            return
        resource = item.data(0, Qt.UserRole)
        self.current_preview = resource.id
        self.detail_title.setText(resource.title)
        self.clear_gallery()
        count = len(resource.paks) or len(resource.files)
        kind = "archive" if resource.paks else "file"
        self.detail_info = f"{resource.detail}\n{count} {kind}{'s' * (count > 1)} · {megabytes(resource.size)}"
        if resource.id in self.previews:
            self.show_thumbnails(resource.id, self.previews[resource.id])
        elif resource.paks:
            self.detail_text.setText(self.detail_info + "\n\nLoading preview…")
            QThreadPool.globalInstance().start(PreviewTask(resource, self.signals))
        else:
            self.detail_text.setText(self.detail_info)

    def clear_gallery(self):
        while self.gallery.count():
            widget = self.gallery.takeAt(0).widget()
            widget.hide()
            widget.deleteLater()

    def show_thumbnails(self, key, images):
        self.previews[key] = images
        if key != getattr(self, "current_preview", None):
            return
        self.clear_gallery()
        self.detail_text.setText(self.detail_info + ("" if images else "\n\nNo texture to preview."))
        for index, (name, image) in enumerate(images):
            picture = QLabel()
            picture.setFixedSize(128, 128)
            picture.setAlignment(Qt.AlignCenter)
            picture.setPixmap(QPixmap.fromImage(image))
            picture.setToolTip(name)
            self.gallery.addWidget(picture, index // 2, index % 2)

    # Destination --------------------------------------------------------

    @property
    def target(self):
        return self.targets[self.formats.checkedButton().property("target")]

    def select_target(self, key):
        for index, card in enumerate(self.formats.buttons()):
            if card.property("target") == key:
                card.setChecked(True)
                self.option_pages.setCurrentIndex(index)
        target = self.target
        self.out_label.setText(target.out_label)
        self.out_edit.setText(self.settings.value(f"out/{key}", str(ROOT / target.default_folder)))
        self.destination_changed()

    def destination_changed(self):
        if self.formats.checkedButton() is None:
            return
        out = self.out_path()
        reason = "Choose a destination folder." if not out else self.target.check(out)
        self.notice.setObjectName("problem" if reason else "muted")
        self.notice.style().polish(self.notice)
        self.notice.setText(reason or self.target.notice(out))

    def out_path(self):
        text = self.out_edit.text().strip()
        return ROOT / Path(text).expanduser() if text else None

    def choose_destination(self):
        start = self.out_path() or ROOT
        while not start.is_dir() and start != start.parent:
            start = start.parent
        folder = QFileDialog.getExistingDirectory(self, self.target.out_label, str(start))
        if folder:
            self.out_edit.setText(folder)

    def choose_program(self, edit):
        path, _ = QFileDialog.getOpenFileName(self, "Choose program", edit.text() or str(Path.home()))
        if path:
            edit.setText(path)

    def open_destination(self):
        QDesktopServices.openUrl(QUrl.fromLocalFile(self.destination))

    # Export -------------------------------------------------------------

    def arguments(self):
        target, out = self.target, self.out_path()
        args = ["--game", str(self.kb), "--target", target.id, "--out", str(out)]
        for key, read in self.option_readers[target.id].items():
            args += ["--option", f"{key}={read()}"]
        return args + [item.id for item in self.resources if item.id in self.selected]

    def start(self):
        out = self.out_path()
        reason = "Choose a destination folder." if not out else self.target.check(out)
        if reason or not self.selected:
            self.summary.setText(reason or "Tick at least one resource above.")
            return
        self.destination = str(out)
        self.settings.setValue("target", self.target.id)
        self.settings.setValue(f"out/{self.target.id}", self.out_edit.text().strip())
        for option in self.target.options:
            if option.kind == "program":
                self.settings.setValue(f"option/{option.key}", self.option_readers[self.target.id][option.key]())
        self.log.clear()
        self.buffer = ""
        self.set_busy(True)
        self.progress.setRange(0, 0)
        self.summary.setText("Reading the game files…")
        self.log.appendPlainText("$ " + self.runner.run_module("tools.export", self.arguments()) + "\n")

    def set_busy(self, busy):
        for widget in (self.browser, self.output, self.change_game, self.extract_button):
            widget.setEnabled(not busy)
        self.cancel_button.setVisible(busy)
        self.details_button.show()
        self.progress.setVisible(busy)
        self.open_button.setVisible(False)

    def toggle_log(self):
        visible = self.log.isHidden()
        self.log.setVisible(visible)
        # Give the log the room of the output settings on small screens.
        self.output.setVisible(not visible)
        self.details_button.setText("Hide details" if visible else "Show details")

    def read_output(self, text):
        *lines, self.buffer = (self.buffer + text).split("\n")
        shown = []
        for line in lines:
            if line.startswith(PROGRESS + " "):
                _, done, total, what = line.split(" ", 3)
                self.progress.setRange(0, int(total))
                self.progress.setValue(int(done))
                self.summary.setText(f"{what}  ({int(done)} / {total})")
            else:
                shown.append(line.rstrip("\r"))
        if shown:
            self.log.appendPlainText("\n".join(shown))

    def finished(self, code, crashed):
        if self.buffer:
            self.log.appendPlainText(self.buffer)
            self.buffer = ""
        self.set_busy(False)
        self.extract_button.setEnabled(bool(self.selected))
        if self.runner.cancelled:
            self.summary.setText("Cancelled. Partial files may remain in the destination.")
            return
        if code == 0 and not crashed:
            self.summary.setText(f"✓ Done. Your files are in {self.destination}")
        elif code == 2 and not crashed:
            self.summary.setText("Finished with some problems: see the details.")
        else:
            self.summary.setText("The export failed: see the details.")
        self.open_button.setVisible(Path(self.destination).is_dir())
        if code and self.log.isHidden():
            self.toggle_log()
        self.log.moveCursor(QTextCursor.End)
