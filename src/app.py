"""
─────────────────────────────────────────────────────────────
PySide6 GUI frontend for create_dotfile_symlinks.ps1
Requires Python 3.10+  •  pip install PySide6
─────────────────────────────────────────────────────────────
On startup the script checks for Administrator privileges.
If not elevated it re-launches itself via UAC (ShellExecute
runas) so symlink creation always has the required rights.
─────────────────────────────────────────────────────────────
"""

# ----- Built-In Modules-----
import ctypes
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

# ----- PySide6 Modules-----
from PySide6.QtCore import Qt, QThread, Signal, Slot
from PySide6.QtGui import QColor, QFont, QTextCursor
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)


# ── Admin elevation (Windows only) ────────────────────────
def _is_admin() -> bool:
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def _relaunch_as_admin() -> None:
    script: str = sys.argv[0]
    params: str = " ".join(f'"{a}"' for a in sys.argv[1:])
    ctypes.windll.shell32.ShellExecuteW(
        None, "runas", sys.executable, f'"{script}" {params}', None, 1
    )
    sys.exit(0)


# ── Palette ───────────────────────────────────────────────
class colors:
    bg: str = "#1A1D23"
    panel: str = "#23272F"
    border: str = "#2E3340"
    accent: str = "#4F9EFF"
    green: str = "#3DDC97"
    amber: str = "#F4A234"
    red: str = "#E05C5C"
    text: str = "#E8ECF4"
    muted: str = "#7A8299"
    input_bg: str = "#2A2F3A"
    btn_blue: str = "#3A7BD5"
    btn_green: str = "#27AE60"
    btn_amber: str = "#C0762A"
    btn_grey: str = "#4A4A4A"
    tag_dry: str = "#A78BFA"


FONT_MONO = QFont("Consolas", 10)
FONT_MONO_S = QFont("Consolas", 9)
FONT_HEAD = QFont("Consolas", 10, QFont.Weight.Bold)
FONT_TITLE = QFont("Consolas", 14, QFont.Weight.Bold)
FONT_LOG = QFont("Consolas", 9)

# ── Tag → QColor mapping ─────────────────────────────────
TAG_COLORS: dict[str, QColor] = {
    "sep": QColor(colors.border),
    "head": QColor(colors.accent),
    "ok": QColor(colors.green),
    "fail": QColor(colors.red),
    "warn": QColor(colors.amber),
    "dry": QColor(colors.tag_dry),
    "skip": QColor(colors.amber),
    "info": QColor(colors.accent),
    "muted": QColor(colors.muted),
    "cmd": QColor(colors.text),
}


# ── Stylesheet ────────────────────────────────────────────
STYLE: str = f"""
    QMainWindow, QWidget {{
        background-color: {colors.bg};
        color: {colors.text};
    }}

    QFrame#divider {{
        background-color: {colors.border};
        max-height: 1px;
    }}
    QFrame#optionsPanel {{
        background-color: {colors.panel};
        border: 1px solid {colors.border};
        border-radius: 8px;
    }}

    QLineEdit {{
        background-color: {colors.input_bg};
        color: {colors.text};
        border: 1px solid {colors.border};
        border-radius: 6px;
        padding: 6px 10px;
        font: 10pt Consolas;
    }}
    QLineEdit:focus {{
        border: 1px solid {colors.accent};
    }}

    QPushButton {{
        border-radius: 8px;
        font: bold 10pt Consolas;
        padding: 6px 14px;
        color: {colors.text};
    }}

    QPushButton#btnRun {{
        background-color: {colors.btn_green};
    }}
    QPushButton#btnRun:hover {{
        background-color: {colors.accent};
    }}

    QPushButton#btnDry {{
        background-color: {colors.btn_amber};
    }}
    QPushButton#btnDry:hover {{
        background-color: {colors.accent};
    }}

    QPushButton#btnDry:disabled {{
        background-color: {colors.btn_grey};
        color: {colors.muted};
    }}

    QPushButton#btnCopy {{
        background-color: {colors.btn_blue};
    }}
    QPushButton#btnCopy:hover {{
        background-color: {colors.accent};
    }}

    QPushButton#btnClear {{
        background-color: {colors.btn_grey};
    }}
    QPushButton#btnClear:hover {{
        background-color: {colors.accent};
    }}

    QPushButton:disabled {{
        background-color: {colors.btn_grey};
        color: {colors.muted};
    }}

    QCheckBox {{
        color: {colors.text};
        font: 10pt Consolas;
        spacing: 8px;
        background: transparent;
    }}
    QCheckBox::indicator {{
        width: 18px;
        height: 18px;
        border: 2px solid {colors.border};
        border-radius: 4px;
        background-color: {colors.input_bg};
    }}
    QCheckBox::indicator:checked {{
        background-color: {colors.accent};
        border-color: {colors.accent};
    }}
    QCheckBox::indicator:hover {{
        border-color: {colors.accent};
    }}

    QFrame#separator {{
        background-color: {colors.border};
        max-height: 1px;
        border: none;
    }}

    QTextEdit#log {{
        background-color: {colors.panel};
        color: {colors.text};
        border: 1px solid {colors.border};
        border-radius: 8px;
        font: 9pt Consolas;
        padding: 6px;
    }}

    QScrollArea {{
        background-color: transparent;
        border: none;
    }}
    QScrollBar:vertical {{
        background-color: {colors.panel};
        width: 8px;
    }}
    QScrollBar::handle:vertical {{
        background-color: {colors.border};
        min-height: 20px;
    }}
    QScrollBar::handle:vertical:hover {{
        background-color: {colors.muted};
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0;
    }}
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
        background: none;
    }}
    QScrollBar:horizontal {{
        background-color: {colors.panel};
        height: 8px;
    }}
    QScrollBar::handle:horizontal {{
        background-color: {colors.border};
        min-width: 20px;
    }}
    QScrollBar::handle:horizontal:hover {{
        background-color: {colors.muted};
    }}
    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
        width: 0;
    }}
    QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{
        background: none;
    }}
    """


# ── Tooltip helper ────────────────────────────────────────
class ToolTip:
    def __init__(self, widget: QWidget, text: str) -> None:
        self.widget = widget
        self.text = text
        self.tip: QWidget | None = None
        widget.setMouseTracking(True)
        widget.enterEvent = self._show
        widget.leaveEvent = self._hide

    def _show(self, event=None) -> None:
        if self.tip:
            return
        pos = self.widget.mapToGlobal(self.widget.rect().bottomLeft())
        self.tip = QWidget()
        self.tip.setWindowFlags(
            Qt.WindowType.ToolTip | Qt.WindowType.FramelessWindowHint
        )
        self.tip.setStyleSheet(
            f"background-color: {colors.panel}; border: 1px solid {colors.border}; border-radius: 6px;"
        )
        lbl = QLabel(self.text)
        lbl.setFont(FONT_MONO_S)
        lbl.setStyleSheet(f"color: {colors.text}; padding: 6px 10px;")
        lbl.setWordWrap(True)
        lbl.setMaximumWidth(280)
        layout = QVBoxLayout(self.tip)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(lbl)
        self.tip.move(pos.x(), pos.y() + 4)
        self.tip.show()

    def _hide(self, event=None) -> None:
        if self.tip:
            self.tip.deleteLater()
            self.tip = None


# ── Worker thread for running PowerShell ──────────────────
class RunWorker(QThread):
    line_received = Signal(str)
    finished = Signal(int)

    def __init__(self, args: list[str], env: dict, parent=None) -> None:
        super().__init__(parent)
        self._args = args
        self._env = env

    def run(self) -> None:
        try:
            proc = subprocess.Popen(
                self._args,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                env=self._env,
            )
            for line in proc.stdout:
                self.line_received.emit(line.rstrip("\r\n"))
            proc.wait()
            self.finished.emit(proc.returncode)
        except FileNotFoundError:
            self.line_received.emit(
                "[ERROR] powershell.exe not found. Is this Windows?"
            )
            self.finished.emit(-1)
        except Exception as exc:
            self.line_received.emit(f"[ERROR] {exc}")
            self.finished.emit(-1)


# ══════════════════════════════════════════════════════════
class DotfileGUI(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self._running = False
        self._worker: RunWorker | None = None
        self.setWindowTitle("Dotfile Symlinks Manager")
        self.setMinimumSize(800, 700)
        self.resize(900, 750)
        self._center()
        self._build_ui()

    # ── Centre window ─────────────────────────────────────
    def _center(self) -> None:
        screen = QApplication.primaryScreen()
        if screen:
            geo = screen.availableGeometry()
            x = (geo.width() - self.width()) // 2 + geo.x()
            y = (geo.height() - self.height()) // 2 + geo.y()
            self.move(x, y)

    # ── Full UI ───────────────────────────────────────────
    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(20, 14, 20, 14)
        root.setSpacing(6)

        # ── Title row ──
        title_row = QHBoxLayout()
        title_lbl = QLabel("Dotfile Symlinks Manager")
        title_lbl.setFont(FONT_TITLE)
        title_lbl.setStyleSheet(f"color: {colors.accent};")
        title_row.addWidget(title_lbl)
        title_row.addStretch()

        admin_color = colors.green if _is_admin() else colors.red
        admin_text = "Administrator" if _is_admin() else "Not Administrator"
        self.lbl_admin = QLabel(admin_text)
        self.lbl_admin.setFont(FONT_MONO_S)
        self.lbl_admin.setStyleSheet(f"color: {admin_color};")
        title_row.addWidget(self.lbl_admin)

        self.status_dot = QLabel("●")
        self.status_dot.setFont(QFont("Consolas", 14))
        self.status_dot.setStyleSheet(f"color: {colors.muted};")
        title_row.addWidget(self.status_dot)
        root.addLayout(title_row)

        sub = QLabel("Frontend for create_dotfile_symlinks.ps1")
        sub.setFont(FONT_MONO_S)
        sub.setStyleSheet(f"color: {colors.muted};")
        root.addWidget(sub)

        root.addWidget(self._divider())

        # ── Two-column section ──
        cols = QHBoxLayout()
        cols.setSpacing(12)

        left_col = QVBoxLayout()
        left_col.setSpacing(4)
        self._build_script_section(left_col)
        self._build_config_section(left_col)
        self._build_githubdir_section(left_col)
        left_col.addStretch()
        cols.addLayout(left_col, stretch=3)

        self._build_options_panel(cols)
        root.addLayout(cols)

        root.addWidget(self._divider())

        # ── Buttons ──
        self._build_buttons(root)

        # ── Status label ──
        self.lbl_status = QLabel("Ready.")
        self.lbl_status.setFont(FONT_MONO_S)
        self.lbl_status.setStyleSheet(f"color: {colors.muted};")
        root.addWidget(self.lbl_status)

        root.addWidget(self._divider())

        # ── Log ──
        self._build_log(root)

        footer = QLabel(
            "Symlink creation requires Administrator privileges on Windows."
        )
        footer.setFont(FONT_MONO_S)
        footer.setStyleSheet(f"color: {colors.muted};")
        root.addWidget(footer)

    # ── Section builders ──────────────────────────────────

    def _build_script_section(self, layout: QVBoxLayout) -> None:
        lbl = self._section_label("SCRIPT PATH")
        layout.addWidget(lbl)

        row = QHBoxLayout()
        row.setSpacing(6)
        self.var_script = QLineEdit(
            str(Path(__file__).parent / "script" / "symlinks.ps1")
        )
        row.addWidget(self.var_script, stretch=1)
        btn = self._make_btn("Browse", colors.btn_blue, 80, self._browse_script)
        row.addWidget(btn)
        layout.addLayout(row)

        muted = self._muted_label("Path to the .ps1 file")
        layout.addWidget(muted)

    def _build_config_section(self, layout: QVBoxLayout) -> None:
        lbl = self._section_label("CONFIG PATH  (-ConfigPath)")
        layout.addWidget(lbl)

        row = QHBoxLayout()
        row.setSpacing(6)
        self.var_config = QLineEdit()
        self.var_config.setPlaceholderText("")
        row.addWidget(self.var_config, stretch=1)
        btn = self._make_btn("Browse", colors.btn_blue, 80, self._browse_config)
        row.addWidget(btn)
        layout.addLayout(row)

        muted = self._muted_label("Leave blank → uses %GITHUB_DIR%\\.config")
        layout.addWidget(muted)

    def _build_githubdir_section(self, layout: QVBoxLayout) -> None:
        lbl = self._section_label("GITHUB_DIR OVERRIDE")
        layout.addWidget(lbl)

        row = QHBoxLayout()
        row.setSpacing(6)
        self.var_githubdir = QLineEdit()
        row.addWidget(self.var_githubdir, stretch=1)
        btn = self._make_btn("…", colors.btn_blue, 40, self._browse_githubdir)
        row.addWidget(btn)
        layout.addLayout(row)

        current_gh = os.environ.get("GITHUB_DIR", "(not set)")
        muted = self._muted_label(f"Current env: {current_gh}")
        layout.addWidget(muted)

    def _build_options_panel(self, parent_layout: QHBoxLayout) -> None:
        panel = QFrame()
        panel.setObjectName("optionsPanel")
        panel_layout = QVBoxLayout(panel)
        panel_layout.setContentsMargins(14, 14, 14, 14)
        panel_layout.setSpacing(0)

        hdr = QLabel("OPTIONS")
        hdr.setFont(FONT_HEAD)
        hdr.setStyleSheet(f"color: {colors.accent}; background-color: transparent;")
        panel_layout.addWidget(hdr)
        panel_layout.addSpacing(6)

        self.chk_force = QCheckBox("-ForceRecreate")
        self.chk_dry = QCheckBox("-DryRun")
        self.chk_dirs = QCheckBox("-CreateDirectories")

        self.chk_force.stateChanged.connect(self._on_dry_toggle)
        self.chk_dry.stateChanged.connect(self._on_dry_toggle)

        ToolTip(self.chk_force, "Overwrite existing symlinks / non-symlinks")
        ToolTip(self.chk_dry, "Simulate — no changes written to disk")
        ToolTip(self.chk_dirs, "Auto-create missing parent directories")

        for i, chk in enumerate([self.chk_force, self.chk_dry, self.chk_dirs]):
            if i > 0:
                sep = QFrame()
                sep.setObjectName("separator")
                sep.setFixedHeight(1)
                panel_layout.addSpacing(6)
                panel_layout.addWidget(sep)
                panel_layout.addSpacing(6)
            panel_layout.addWidget(chk)

        panel_layout.addStretch()
        parent_layout.addWidget(panel, stretch=3)

    def _build_buttons(self, layout: QVBoxLayout) -> None:
        row = QHBoxLayout()
        row.setSpacing(8)

        self.btn_run = self._make_btn(
            "Run Script", colors.btn_green, 140, self._run_script
        )
        self.btn_run.setObjectName("btnRun")
        row.addWidget(self.btn_run)

        self.btn_dry = self._make_btn(
            "Quick Dry Run", colors.btn_amber, 150, self._quick_dry_run
        )
        self.btn_dry.setObjectName("btnDry")
        row.addWidget(self.btn_dry)

        btn_copy = self._make_btn(
            "Copy Command", colors.btn_blue, 140, self._copy_command
        )
        btn_copy.setObjectName("btnCopy")
        row.addWidget(btn_copy)

        btn_clear = self._make_btn("Clear Log", colors.btn_grey, 110, self._clear_log)
        btn_clear.setObjectName("btnClear")
        row.addWidget(btn_clear)

        row.addStretch()
        layout.addLayout(row)

    def _build_log(self, layout: QVBoxLayout) -> None:
        hdr_row = QHBoxLayout()
        lbl = QLabel("OUTPUT LOG")
        lbl.setFont(FONT_HEAD)
        lbl.setStyleSheet(f"color: {colors.accent};")
        hdr_row.addWidget(lbl)
        hdr_row.addStretch()
        layout.addLayout(hdr_row)

        self.log = QTextEdit()
        self.log.setObjectName("log")
        self.log.setReadOnly(True)
        self.log.setFont(FONT_LOG)
        layout.addWidget(self.log, stretch=1)

    # ── Widget helpers ────────────────────────────────────

    def _make_btn(self, text: str, bg: str, width: int, cmd=None) -> QPushButton:
        btn = QPushButton(text)
        btn.setFixedWidth(width)
        btn.setFixedHeight(34)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        if cmd:
            btn.clicked.connect(cmd)
        return btn

    def _section_label(self, text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setFont(FONT_HEAD)
        lbl.setStyleSheet(f"color: {colors.accent};")
        return lbl

    def _muted_label(self, text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setFont(FONT_MONO_S)
        lbl.setStyleSheet(f"color: {colors.muted};")
        return lbl

    def _divider(self) -> QFrame:
        f = QFrame()
        f.setObjectName("divider")
        f.setFixedHeight(1)
        return f

    # ── Browse callbacks ──────────────────────────────────

    def _browse_script(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Select PowerShell script",
            str(Path(__file__).parent),
            "PowerShell Scripts (*.ps1);;All files (*.*)",
        )
        if path:
            self.var_script.setText(path)

    def _browse_config(self) -> None:
        path = QFileDialog.getExistingDirectory(
            self,
            "Select Config Path (.config directory)",
            self.var_config.text() or str(Path.home()),
        )
        if path:
            self.var_config.setText(path)

    def _browse_githubdir(self) -> None:
        path = QFileDialog.getExistingDirectory(
            self,
            "Select GITHUB_DIR",
            self.var_githubdir.text() or str(Path.home()),
        )
        if path:
            self.var_githubdir.setText(path)

    # ── Dry-run checkbox ↔ Quick Dry Run sync ─────────────

    @Slot()
    def _on_dry_toggle(self) -> None:
        if self.chk_dry.isChecked():
            self.btn_dry.setEnabled(False)
            self.btn_dry.setText("Already Enabled")
        else:
            self.btn_dry.setEnabled(True)
            self.btn_dry.setText("Quick Dry Run")

    # ── Command builder ───────────────────────────────────

    def _build_ps_args(self, force_dry: bool = False) -> list[str]:
        args = [
            "powershell.exe",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            self.var_script.text().strip() or "script/symlinks.ps1",
        ]
        cfg = self.var_config.text().strip()
        if cfg:
            args += ["-ConfigPath", cfg]
        if self.chk_force.isChecked():
            args.append("-ForceRecreate")
        if self.chk_dry.isChecked() or force_dry:
            args.append("-DryRun")
        if self.chk_dirs.isChecked():
            args.append("-CreateDirectories")
        return args

    def _command_str(self, force_dry: bool = False) -> str:
        return " ".join(
            f'"{a}"' if " " in a else a for a in self._build_ps_args(force_dry)
        )

    # ── Log helpers ───────────────────────────────────────

    def _log(self, text: str, tag: str = "cmd") -> None:
        self.log.moveCursor(QTextCursor.MoveOperation.End)
        self.log.setTextColor(TAG_COLORS.get(tag, TAG_COLORS["cmd"]))
        self.log.append(text)

    def _log_sep(self) -> None:
        self._log("─" * 72, "sep")

    def _classify_line(self, line: str) -> str:
        u = line.upper()
        if any(x in u for x in ("[SUCCESS]", "[DRY-RUN]", "SUCCESSFULLY")):
            return "ok"
        if any(x in u for x in ("[FAIL]", "[ERROR]", "ERROR")):
            return "fail"
        if any(x in u for x in ("[WARN]", "WARNING")):
            return "warn"
        if "[SKIP]" in u:
            return "skip"
        if "[DRY" in u:
            return "dry"
        if any(x in u for x in ("[INFO]", "[CREATE]", "PROCESSING", "FOUND")):
            return "info"
        if "===" in line or "---" in line:
            return "sep"
        return "cmd"

    def _set_status(self, text: str, color: str | None = None) -> None:
        self.lbl_status.setText(text)
        self.lbl_status.setStyleSheet(f"color: {color or colors.muted};")

    def _set_dot(self, color: str) -> None:
        self.status_dot.setStyleSheet(f"color: {color};")

    def _clear_log(self) -> None:
        self.log.clear()
        self._set_status("Log cleared.")

    def _copy_command(self) -> None:
        cmd = self._command_str()
        QApplication.clipboard().setText(cmd)
        self._set_status("Command copied to clipboard.", colors.accent)
        self._log_sep()
        self._log(f"[CLIPBOARD] {cmd}", "info")

    # ── Run logic ─────────────────────────────────────────

    def _run_script(self) -> None:
        if self._running:
            return
        self._start_run(force_dry=False)

    def _quick_dry_run(self) -> None:
        if self._running:
            return
        self._start_run(force_dry=True)

    def _start_run(self, force_dry: bool) -> None:
        script = self.var_script.text().strip()
        if not script:
            QMessageBox.critical(
                self, "Missing Script", "Please specify the path to the .ps1 script."
            )
            return

        self._running = True
        self.btn_run.setEnabled(False)
        if not self.chk_dry.isChecked():
            self.btn_dry.setEnabled(False)
        self._set_dot(colors.amber)

        args = self._build_ps_args(force_dry=force_dry)
        label = "DRY RUN" if (force_dry or self.chk_dry.isChecked()) else "RUN"

        self._log_sep()
        self._log(f"[{label}]  {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", "head")
        self._log(f"[CMD]  {self._command_str(force_dry)}", "muted")
        self._log_sep()

        env = os.environ.copy()
        gh = self.var_githubdir.text().strip()
        if gh:
            env["GITHUB_DIR"] = gh
            self._log(f"[ENV]  GITHUB_DIR → {gh}", "info")

        self._worker = RunWorker(args, env, self)
        self._worker.line_received.connect(self._on_line)
        self._worker.finished.connect(self._on_finished)
        self._worker.start()

    @Slot(str)
    def _on_line(self, line: str) -> None:
        tag: str = self._classify_line(line)
        self._log(line, tag)

    @Slot(int)
    def _on_finished(self, rc: int) -> None:
        self._log_sep()
        if rc == 0:
            self._log("[DONE] Script completed successfully.", "ok")
            self._set_dot(colors.green)
            self._set_status(
                f"Done at {datetime.now().strftime('%H:%M:%S')}.", colors.green
            )
        else:
            self._log(f"[DONE] Script exited with code {rc}.", "fail")
            self._set_dot(colors.red)
            self._set_status(f"Exited with code {rc}.", colors.red)
        self._log_sep()
        self._running = False
        self.btn_run.setEnabled(True)
        self._on_dry_toggle()
        self._worker = None


# ══════════════════════════════════════════════════════════
def main() -> None:
    app = QApplication(sys.argv)
    app.setStyleSheet(STYLE)

    if sys.platform == "win32" and not _is_admin():
        reply = QMessageBox.question(
            None,
            "Administrator Required",
            "This tool creates symbolic links which require Administrator privileges.\n\n"
            "Relaunch as Administrator now?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            _relaunch_as_admin()
            return
        else:
            QMessageBox.critical(
                None,
                "Administrator Required",
                "Cannot continue without Administrator privileges.\n"
                "Please restart the application and choose 'Yes' to relaunch as Administrator.",
            )
            return

    window = DotfileGUI()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
