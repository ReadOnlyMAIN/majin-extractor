"""Qt desktop launcher. Keep resource processing in the existing CLI modules."""

import codecs
import os
import signal
import shlex
import subprocess
import sys

from PySide6.QtCore import QProcess, QProcessEnvironment, Qt, QUrl
from PySide6.QtGui import QDesktopServices, QTextCursor
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QFileDialog, QFormLayout, QHBoxLayout,
    QLabel, QLineEdit, QMessageBox, QPlainTextEdit, QPushButton, QScrollArea,
    QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
)

from .catalog import DDS, GROUPS, PAK, ROOT, XET, MapVfxTool


def open_folder(edit):
    path = ROOT / (edit.text().strip() or edit.property("default_folder") or "")
    if not path.is_dir() or not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))):
        QMessageBox.information(edit, "Open folder", f"Could not open {path}")


def browse(edit, kind):
    current = ROOT / edit.text()
    start = current if current.exists() else current.parent
    if not start.exists():
        start = ROOT
    if kind == "folder":
        path = QFileDialog.getExistingDirectory(edit, "Choose folder", str(start))
    elif kind == "save":
        path, _ = QFileDialog.getSaveFileName(edit, "Save as", str(current))
    else:
        path, _ = QFileDialog.getOpenFileName(edit, "Choose file", str(start))
    if path:
        edit.setText(path)


def configure_map_vfx(form):
    def control(row):
        return form.itemAt(row, QFormLayout.FieldRole).layout().itemAt(0).widget()

    mode = form.itemAt(0, QFormLayout.FieldRole).widget()
    number, output, project, executable, scene, parent = map(control, (1, 3, 4, 5, 6, 7))
    executable.setPlaceholderText("godot on PATH")

    def refresh():
        for row in (4, 5, 6, 7):
            form.setRowVisible(row, mode.currentIndex() >= (1 if row < 6 else 2))
        value = number.text().strip()
        valid = value.isascii() and value.isdecimal() and len(value) <= 9
        folder = f"output/map{int(value):03d}-vfx" if valid else ""
        output.setProperty("default_folder", folder)
        output.setPlaceholderText(folder)
        scene.setPlaceholderText("castle_opening.tscn" if value == "513" else "Project-relative .tscn path")
        parent.setPlaceholderText("Map513" if value == "513" else "Direct child of the scene root")

    def choose_scene():
        base = ROOT / project.text().strip()
        path, _ = QFileDialog.getOpenFileName(scene, "Choose target scene", str(base), "Godot scenes (*.tscn)")
        if path:
            scene.setText(path)

    button = QPushButton("File…")
    button.clicked.connect(choose_scene)
    form.itemAt(6, QFormLayout.FieldRole).layout().addWidget(button)
    mode.currentIndexChanged.connect(refresh)
    number.textChanged.connect(refresh)
    refresh()


def add_field(form, field):
    if field.kind == "flag":
        box = QCheckBox(field.label)
        box.setChecked(field.default)
        form.addRow("", box)
        return box.isChecked
    if field.kind == "choice":
        combo = QComboBox()
        combo.addItems(field.choices)
        combo.setCurrentText(field.default)
        form.addRow(field.label, combo)
        return combo.currentText

    row = QHBoxLayout()
    edit = QLineEdit(field.default)
    if field.optional:
        edit.setPlaceholderText("Optional")
    row.addWidget(edit, 1)
    if field.kind in ("file", "source", "program", "save"):
        button = QPushButton("Save as…" if field.kind == "save" else "File…")
        button.clicked.connect(lambda: browse(edit, field.kind))
        row.addWidget(button)
    if field.kind in ("folder", "destination", "source"):
        button = QPushButton("Folder…")
        button.clicked.connect(lambda: browse(edit, "folder"))
        row.addWidget(button)
    if field.kind == "destination":
        button = QPushButton("Open")
        button.setToolTip("Show the output folder in your file manager")
        button.clicked.connect(lambda: open_folder(edit))
        row.addWidget(button)
    form.addRow(field.label, row)
    return edit.text


class Launcher(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Majin Extractor")
        self.resize(1080, 790)
        self.setStyleSheet("""
            QTreeWidget { border: none; background: #192f32; color: #eef6f4; padding: 8px; }
            QTreeWidget::item { padding: 6px 2px; }
            QTreeWidget::item:selected { background: #306461; border-radius: 4px; }
            QLabel#title { font-size: 23px; font-weight: bold; }
            QLineEdit, QComboBox { min-height: 28px; }
            QPushButton { padding: 5px 10px; }
            QPushButton#run { background: #14736c; color: white; border-radius: 5px;
                               padding: 9px 22px; font-weight: bold; }
            QPushButton#run:hover { background: #0e5953; }
            QPushButton#run:disabled { background: #687979; }
            QPlainTextEdit { background: #122326; color: #d7ece6; padding: 8px; border: none; }
        """)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setFixedWidth(265)
        self.tree.setIndentation(12)
        self.tree.setExpandsOnDoubleClick(False)
        layout.addWidget(self.tree)
        for group, tools in GROUPS.items():
            parent = QTreeWidgetItem(self.tree, [group])
            parent.setFlags(Qt.ItemIsEnabled)
            font = parent.font(0)
            font.setBold(True)
            parent.setFont(0, font)
            for tool in tools:
                item = QTreeWidgetItem(parent, [tool.title])
                item.setData(0, Qt.UserRole, tool)
            parent.setExpanded(group != "Research")

        body = QVBoxLayout()
        body.setContentsMargins(18, 20, 24, 20)
        body.setSpacing(12)
        layout.addLayout(body, 1)
        self.title = QLabel()
        self.title.setObjectName("title")
        body.addWidget(self.title)
        self.description = QLabel()
        self.description.setWordWrap(True)
        body.addWidget(self.description)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QScrollArea.NoFrame)
        body.addWidget(self.scroll, 3)

        bar = QHBoxLayout()
        body.addLayout(bar)
        self.status = QLabel("Ready")
        bar.addWidget(self.status, 1)
        self.help = QPushButton("CLI help")
        self.help.clicked.connect(lambda: self.start(show_help=True))
        self.stop = QPushButton("Stop")
        self.stop.setEnabled(False)
        self.stop.clicked.connect(self.cancel)
        self.execute = QPushButton("Run")
        self.execute.setObjectName("run")
        self.execute.clicked.connect(self.start)
        for button in (self.help, self.stop, self.execute):
            bar.addWidget(button)

        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumBlockCount(4000)
        self.log.setPlaceholderText("Commands and output will appear here.")
        body.addWidget(self.log, 2)
        footer = QHBoxLayout()
        body.addLayout(footer)
        footer.addWidget(QLabel("Relative paths start in the extractor folder."), 1)
        open_root = QPushButton("Open extractor folder")
        open_root.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(ROOT))))
        footer.addWidget(open_root)

        self.process = QProcess(self)
        if os.name == "posix":
            # Keep Godot, ffmpeg and nested converters in a separate process group.
            self.process.setUnixProcessParameters(QProcess.UnixProcessFlag.CreateNewSession)
        self.process.setWorkingDirectory(str(ROOT))
        self.process.setProcessChannelMode(QProcess.MergedChannels)
        environment = QProcessEnvironment.systemEnvironment()
        environment.insert("PYTHONIOENCODING", "utf-8")
        self.process.setProcessEnvironment(environment)
        self.process.readyReadStandardOutput.connect(self.read_output)
        self.process.finished.connect(self.finished)
        self.process.errorOccurred.connect(self.process_error)
        self.pages = {}
        self.tree.currentItemChanged.connect(self.select)
        self.tree.setCurrentItem(self.tree.topLevelItem(0).child(0))

    def select(self, item):
        if not item or not item.parent():
            return
        self.tool = item.data(0, Qt.UserRole)
        self.title.setText(self.tool.title)
        self.description.setText(self.tool.description)
        pipeline = self.tool.module == "pipeline"
        self.help.setVisible(not pipeline)
        self.execute.setText("Run 3 steps" if pipeline else "Run")
        previous = self.scroll.takeWidget()
        if previous:
            previous.hide()
        if self.tool not in self.pages:
            page = QWidget()
            form = QFormLayout(page)
            form.setContentsMargins(0, 10, 12, 10)
            form.setVerticalSpacing(8)
            form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
            readers = [add_field(form, field) for field in self.tool.fields]
            extra = QLineEdit()
            if isinstance(self.tool, MapVfxTool):
                configure_map_vfx(form)
            elif pipeline:
                hint = QLabel(
                    "For a first run, choose a single .pak file and an empty extraction folder. "
                    "Both converters scan everything in that folder, including previous extractions. "
                    "Files with matching names may be overwritten."
                )
                hint.setWordWrap(True)
                hint.setStyleSheet("background: #dcece8; color: #163f3d; padding: 14px; border-radius: 6px;")
                form.addRow(hint)
            else:
                extra.setPlaceholderText('Optional CLI flags · use double quotes around paths with spaces')
                form.addRow("Extra options", extra)
            self.pages[self.tool] = page, readers, extra
        page, self.readers, self.extra = self.pages[self.tool]
        self.scroll.setWidget(page)
        page.show()

    def start(self, show_help=False):
        if show_help:
            self.pending = [[self.tool.module, "--help"]]
        else:
            try:
                self.pending = self.tool.commands(
                    [read() for read in self.readers], QProcess.splitCommand(self.extra.text())
                )
            except ValueError as error:
                QMessageBox.warning(self, "Check settings", str(error))
                return
        self.total = len(self.pending)
        self.showing_help = show_help
        self.cancelled = False
        self.log.clear()
        self.set_busy(True)
        self.next_step()

    def set_busy(self, busy):
        for widget in (self.tree, self.scroll, self.help, self.execute):
            widget.setEnabled(not busy)
        self.stop.setEnabled(busy)

    def next_step(self):
        module, *args = self.pending.pop(0)
        command = ["-u", "-m", f"tools.{module}", *args]
        display = subprocess.list2cmdline if os.name == "nt" else shlex.join
        self.log.appendPlainText("$ " + display([sys.executable, *command]) + "\n")
        step = {PAK: "Extracting archives", XET: "Converting XET", DDS: "Converting DDS"}
        self.status.setText(
            f"{self.total - len(self.pending)} / {self.total} · {step[module]}"
            if self.total > 1 else "Running…"
        )
        self.decoder = codecs.getincrementaldecoder("utf-8")("replace")
        self.process.start(sys.executable, command)

    def read_output(self, final=False):
        data = bytes(self.process.readAllStandardOutput())
        self.log.moveCursor(QTextCursor.End)
        self.log.insertPlainText(self.decoder.decode(data, final))

    def process_error(self, error):
        if error == QProcess.FailedToStart:
            self.log.appendPlainText(self.process.errorString())
            self.status.setText("Could not start Python")
            self.set_busy(False)

    def finished(self, code, exit_status):
        self.read_output(final=True)
        if self.cancelled:
            self.status.setText("Stopped · partial files may remain")
        elif code or exit_status == QProcess.CrashExit:
            self.status.setText(f"Failed · exit code {code}")
        elif self.pending:
            self.next_step()
            return
        elif self.showing_help:
            self.status.setText("Command help")
            self.log.moveCursor(QTextCursor.Start)
        else:
            self.status.setText("Finished · check output for warnings")
        self.set_busy(False)

    def cancel(self):
        self.cancelled = True
        self.pending.clear()
        pid = self.process.processId()
        if pid and os.name == "posix":
            try:
                os.killpg(pid, signal.SIGKILL)
                return
            except ProcessLookupError:
                pass
        elif pid and os.name == "nt":
            subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"],
                           creationflags=subprocess.CREATE_NO_WINDOW, check=False)
        self.process.kill()

    def closeEvent(self, event):
        if self.process.state() != QProcess.NotRunning:
            event.ignore()
            self.status.setText("Stop the current task before closing")
        else:
            event.accept()


def run():
    app = QApplication(sys.argv)
    window = Launcher()
    window.show()
    return app.exec()
