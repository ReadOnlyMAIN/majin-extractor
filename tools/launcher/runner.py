"""Run a command-line tool of this project without blocking the interface."""

import codecs
import os
import signal
import shlex
import subprocess
import sys

from PySide6.QtCore import QProcess, QProcessEnvironment, Signal

from .catalog import ROOT


class Runner(QProcess):
    text = Signal(str)
    done = Signal(int, bool)  # exit code, crashed or could not start

    def __init__(self, parent=None):
        super().__init__(parent)
        if os.name == "posix":
            # Keep Godot, ffmpeg and nested converters in a separate process group.
            self.setUnixProcessParameters(QProcess.UnixProcessFlag.CreateNewSession)
        self.setWorkingDirectory(str(ROOT))
        self.setProcessChannelMode(QProcess.MergedChannels)
        environment = QProcessEnvironment.systemEnvironment()
        environment.insert("PYTHONIOENCODING", "utf-8")
        self.setProcessEnvironment(environment)
        self.cancelled = False
        self.readyReadStandardOutput.connect(self._read)
        self.finished.connect(self._finished)
        self.errorOccurred.connect(self._error)

    @property
    def busy(self):
        return self.state() != QProcess.NotRunning

    def run_module(self, module, args):
        """Start ``python -m module args`` and return the command for display."""
        command = ["-u", "-m", module, *args]
        display = subprocess.list2cmdline if os.name == "nt" else shlex.join
        self.cancelled = False
        self.decoder = codecs.getincrementaldecoder("utf-8")("replace")
        self.start(sys.executable, command)
        return display([sys.executable, *command])

    def _read(self, final=False):
        self.text.emit(self.decoder.decode(bytes(self.readAllStandardOutput()), final))

    def _finished(self, code, status):
        self._read(final=True)
        self.done.emit(code, status == QProcess.CrashExit)

    def _error(self, error):
        if error == QProcess.FailedToStart:
            self.text.emit(self.errorString())
            self.done.emit(-1, True)

    def cancel(self):
        self.cancelled = True
        pid = self.processId()
        if pid and os.name == "posix":
            try:
                os.killpg(pid, signal.SIGKILL)
                return
            except ProcessLookupError:
                pass
        elif pid and os.name == "nt":
            subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"],
                           creationflags=subprocess.CREATE_NO_WINDOW, check=False)
        self.kill()
