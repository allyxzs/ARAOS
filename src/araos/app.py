"""Janela principal do ARAOS (PyQt6).

Movida do ``araos.py`` original (BETA 037) com todas as abas
preservadas — Dashboard, Code Creator e Architecture — e estas
correções da 1.0:

* import de ``winshell`` guardado (só existe no Windows);
* ``QMovie("anim.gif")`` só é usado se o arquivo existir;
* removidos os imports não usados (``pyautogui``, ``json``, ``os``,
  ``shutil``, ``time``);
* o monitoramento usa :class:`SystemSampler` e o Architecture Mode usa
  o :class:`MonitorWorker` corrigido (timer criado na thread);
* título da janela: ``ARAOS 1.0``.
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
from collections import deque
from pathlib import Path

try:
    import winshell  # noqa: F401  (só existe no Windows; o template usa)
except ImportError:  # pragma: no cover - fora do Windows
    winshell = None

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QProgressBar, QStatusBar, QTabWidget, QTextEdit, QPushButton,
    QFileDialog, QSplitter, QLabel, QListWidget, QMessageBox, QCheckBox,
)
from PyQt6.QtGui import QAction, QPalette, QColor, QFont, QPainter, QMovie
from PyQt6.QtCore import (
    QTimer, Qt, QThread, QElapsedTimer, QMetaObject,
)
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as BaseCanvas
from matplotlib.figure import Figure

from araos.config import Settings
from araos.monitor import SystemSampler
from araos.remediation import AutoExecutor
from araos.worker import MonitorWorker


class FPSCanvas(BaseCanvas):
    """Canvas com overlay de FPS para os gráficos do Dashboard."""

    def __init__(self, figure, parent=None):
        super().__init__(figure)
        self._last = None
        self._fps = 0.0
        self._count = 0
        self._sum_dt = 0

    def paintEvent(self, event):
        try:
            timer = QElapsedTimer()
            timer.start()
            super().paintEvent(event)
            elapsed = timer.elapsed()
            if self._last is not None:
                dt = elapsed - self._last
                self._sum_dt += dt
                self._count += 1
                if self._count >= 10:
                    self._fps = 1000 * self._count / self._sum_dt
                    self._sum_dt = 0
                    self._count = 0
            self._last = elapsed

            painter = QPainter(self)
            painter.setPen(QColor("white"))
            painter.drawText(10, 20, f"FPS: {self._fps:.1f}")
            painter.end()
        except Exception as exc:  # noqa: BLE001 - overlay não pode quebrar
            print("FPSCanvas error:", exc)


class MainWindow(QMainWindow):
    """Janela principal: Dashboard, Code Creator e Architecture."""

    def __init__(self, settings: Settings | None = None):
        super().__init__()
        self.setWindowTitle("ARAOS 1.0")
        self.resize(1000, 800)

        self.settings = settings or Settings()
        self.sampler = SystemSampler(history=self.settings.history)

        self._dash_ok = True
        self._arch_ok = True

        self.executor = AutoExecutor(Path(tempfile.gettempdir()) / "ara_auto")
        self.arch_worker = None
        self.arch_thread = None

        sys.excepthook = self._global_exception_hook

        self._init_ui()
        self._init_data()
        self._init_timers()

    def _global_exception_hook(self, exctype, value, tb):
        self._handle_error("dashboard", f"{exctype.__name__}: {value}")

    def _init_ui(self):
        menu = self.menuBar().addMenu("Plugins")
        menu.addAction(QAction("Reload Plugins", self))

        self.tabs = QTabWidget()
        self.setCentralWidget(self.tabs)

        d = QWidget()
        self._build_dashboard(d)
        self.tabs.addTab(d, "Dashboard")
        c = QWidget()
        self._build_code_creator(c)
        self.tabs.addTab(c, "Code Creator")
        a = QWidget()
        self._build_architecture(a)
        self.tabs.addTab(a, "Architecture")

        self.setStatusBar(QStatusBar(self))
        self._apply_dark_theme()

    def _apply_dark_theme(self):
        self.setStyleSheet("""
            QMainWindow { background: #222; }
            QMenuBar, QMenu { background: #333; color: #ddd; }
            QProgressBar { background: #444; color: #fff; border:1px solid #555; }
            QProgressBar::chunk { background: #00c853; }
            QPushButton { background: #444; color: #ddd; border:1px solid #555; }
            QTextEdit, QListWidget, QCheckBox, QLineEdit { background: #1e1e1e; color: #eee; }
        """)

    def _build_dashboard(self, w: QWidget):
        layout = QVBoxLayout(w)
        layout.setContentsMargins(10, 10, 10, 10)
        for attr, fmt in (("cpu_bar", "CPU: %p%"), ("mem_bar", "Memória: %p%"),
                          ("disk_bar", "Disco: %p%")):
            bar = QProgressBar()
            bar.setFormat(fmt)
            bar.setFixedHeight(24)
            setattr(self, attr, bar)
            layout.addWidget(bar)
        fig = Figure(figsize=(12, 9), tight_layout=True)
        fig.patch.set_facecolor("#2b2b2b")
        self.canvas = FPSCanvas(fig)
        self.axes = [fig.add_subplot(2, 2, i + 1) for i in range(4)]
        for ax in self.axes:
            ax.set_facecolor("#313131")
            ax.tick_params(colors="white")
            ax.title.set_color("white")
        layout.addWidget(self.canvas, stretch=2)
        # Animação lenta — só se o arquivo existir (o BETA 037 assumia
        # anim.gif sempre presente e deixava um espaço vazio sem ele).
        anim_path = Path("anim.gif")
        if anim_path.exists():
            anim = QLabel()
            anim.setFixedHeight(150)
            movie = QMovie(str(anim_path))
            movie.setSpeed(30)
            anim.setMovie(movie)
            movie.start()
            layout.addWidget(anim, stretch=1)
        info = QHBoxLayout()
        self.net_label = QLabel("Rede: 0/0 KB/s")
        self.uptime_label = QLabel("Uptime: 0s")
        for lbl in (self.net_label, self.uptime_label):
            lbl.setStyleSheet("color:white;")
        info.addWidget(self.net_label)
        info.addStretch()
        info.addWidget(self.uptime_label)
        layout.addLayout(info)

    def _build_code_creator(self, w: QWidget):
        layout = QVBoxLayout(w)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(6)
        sp = QSplitter(Qt.Orientation.Horizontal)
        layout.addWidget(sp, stretch=1)
        # Editor
        edw = QWidget()
        edl = QVBoxLayout(edw)
        self.editor = QTextEdit()
        self.editor.setFont(QFont("Consolas", 11))
        edl.addWidget(self.editor, stretch=1)
        hl = QHBoxLayout()
        for name, slot in (("New", self._new_file), ("Open", self._open_file),
                           ("Save", self._save_file), ("Run", self._run_code)):
            b = QPushButton(name)
            b.clicked.connect(slot)
            b.setFixedHeight(28)
            hl.addWidget(b)
        edl.addLayout(hl)
        sp.addWidget(edw)
        # Console
        cw = QWidget()
        cl = QVBoxLayout(cw)
        self.console = QTextEdit()
        self.console.setReadOnly(True)
        self.console.setFont(QFont("Consolas", 11))
        cl.addWidget(self.console, stretch=1)
        sp.addWidget(cw)
        sp.setSizes([600, 400])

    def _build_architecture(self, w: QWidget):
        layout = QVBoxLayout(w)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(6)
        self.chk = QCheckBox("Enable Architecture Mode")
        self.chk.stateChanged.connect(self._toggle_arch)
        layout.addWidget(self.chk)
        self.pending = QListWidget()
        self.pending.currentRowChanged.connect(self._show_script)
        layout.addWidget(self.pending, stretch=2)
        self.script_view = QTextEdit()
        self.script_view.setReadOnly(True)
        layout.addWidget(self.script_view, stretch=1)
        btns = QHBoxLayout()
        self.btn_confirm = QPushButton("Confirm")
        self.btn_confirm.clicked.connect(self._confirm)
        self.btn_reject = QPushButton("Reject")
        self.btn_reject.clicked.connect(self._reject)
        btns.addWidget(self.btn_confirm)
        btns.addWidget(self.btn_reject)
        layout.addLayout(btns)

    def _init_data(self):
        self.history = self.settings.history
        self.cpu_h = deque([0] * self.history, maxlen=self.history)
        self.mem_h = deque([0] * self.history, maxlen=self.history)
        self.disk_h = deque([0] * self.history, maxlen=self.history)
        self.net_sent_h = deque([0] * self.history, maxlen=self.history)
        self.net_recv_h = deque([0] * self.history, maxlen=self.history)

    def _init_timers(self):
        self.dash_timer = QTimer(self)
        self.dash_timer.timeout.connect(self._protected_update)
        self.dash_timer.start(1000)

    def _protected_update(self):
        if not self._dash_ok:
            return
        try:
            self._update()
        except Exception as exc:  # noqa: BLE001 - o dashboard não pode morrer
            self._handle_error("dashboard", str(exc))
            self.dash_timer.stop()
            QTimer.singleShot(60000, self.dash_timer.start)

    def _update(self):
        snap = self.sampler.snapshot()
        cpu = snap["cpu_percent"]
        mem = snap["memory_percent"]
        disk = snap["disk_percent"]
        sent = snap["net_sent_kbps"]
        recv = snap["net_recv_kbps"]
        up = int(snap["uptime_s"])

        self.cpu_bar.setValue(int(cpu))
        self.mem_bar.setValue(int(mem))
        self.disk_bar.setValue(int(disk))
        self.net_label.setText(f"Rede: {sent:.1f}/{recv:.1f} KB/s")
        self.uptime_label.setText(f"Uptime: {up}s")

        self.cpu_h.append(cpu)
        self.mem_h.append(mem)
        self.disk_h.append(disk)
        self.net_sent_h.append(sent)
        self.net_recv_h.append(recv)

        x = list(range(-self.history + 1, 1))
        titles = ["CPU (%)", "Memória (%)", "Disco (%)", "Rede (KB/s)"]
        for ax, hist, title in zip(self.axes,
                                   [self.cpu_h, self.mem_h, self.disk_h, None],
                                   titles):
            ax.clear()
            ax.set_facecolor("#313131")
            ax.tick_params(colors="white")
            ax.title.set_color("white")
            if title != "Rede (KB/s)":
                ax.plot(x, list(hist), linewidth=1)
            else:
                ax.plot(x, list(self.net_sent_h), label="Sent", linewidth=1)
                ax.plot(x, list(self.net_recv_h), label="Recv", linewidth=1)
                ax.legend(loc="upper right", facecolor="#313131",
                          edgecolor="white", labelcolor="white")
            ax.set_title(title)
        self.canvas.draw()

    def _toggle_arch(self, state):
        if not self._arch_ok:
            return
        if state == Qt.CheckState.Checked.value:
            self.pending.clear()
            self.script_view.clear()
            if not self.arch_worker:
                self.arch_worker = MonitorWorker(self.settings, self.sampler)
                self.arch_worker.action_ready.connect(self._enqueue)
                self.arch_worker.error_signal.connect(
                    lambda e: self._handle_error("architecture", e)
                )
                self.arch_thread = QThread(self)
                self.arch_worker.moveToThread(self.arch_thread)
                self.arch_thread.started.connect(self.arch_worker.start)
                self.arch_thread.start()
        else:
            if self.arch_worker is not None:
                QMetaObject.invokeMethod(
                    self.arch_worker, "stop", Qt.ConnectionType.QueuedConnection
                )
                if self.arch_thread is not None:
                    self.arch_thread.quit()
                    self.arch_thread.wait(2000)
                self.arch_worker = None
                self.arch_thread = None

    def _enqueue(self, desc: str, code: str):
        item = QListWidget.QListWidgetItem(desc)
        item.setData(Qt.ItemDataRole.UserRole, code)
        self.pending.addItem(item)

    def _show_script(self, idx):
        itm = self.pending.currentItem()
        self.script_view.setPlainText(
            itm.data(Qt.ItemDataRole.UserRole) if itm else ""
        )

    def _confirm(self):
        itm = self.pending.currentItem()
        if not itm:
            return
        name = itm.text()
        code = itm.data(Qt.ItemDataRole.UserRole)
        ok, out = self.executor.run(code, description=name)
        QMessageBox.information(
            self, "Architecture", f"{name}: {'OK' if ok else 'FAIL'}\n\n{out}"
        )
        self.pending.takeItem(self.pending.row(itm))

    def _reject(self):
        idx = self.pending.currentRow()
        if idx >= 0:
            self.pending.takeItem(idx)

    def _new_file(self):
        self.editor.clear()
        self.console.clear()

    def _open_file(self):
        p, _ = QFileDialog.getOpenFileName(self, "Open Python File", "", "*.py")
        if p:
            text = Path(p).read_text(encoding="utf-8")
            self.editor.setPlainText(text)
            self.console.append(f"Opened: {p}")

    def _save_file(self):
        p, _ = QFileDialog.getSaveFileName(self, "Save Python File", "", "*.py")
        if p:
            Path(p).write_text(self.editor.toPlainText(), encoding="utf-8")
            self.console.append(f"Saved: {p}")

    def _run_code(self):
        code = self.editor.toPlainText()
        self.console.clear()
        try:
            compile(code, "<ara>", "exec")
        except Exception as exc:  # noqa: BLE001 - erro de sintaxe do usuário
            self.console.append(f"Syntax Error:\n{exc}")
            return
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".py", delete=False, encoding="utf-8"
        ) as tmp:
            tmp.write(code)
            tp = tmp.name
        res = subprocess.run(
            [sys.executable, tp], capture_output=True, text=True, timeout=10
        )
        self.console.append(res.stdout or "")
        if res.stderr:
            self.console.append(f"Errors:\n{res.stderr}")

    def _handle_error(self, feature: str, msg: str):
        print(f"[{feature} ERROR] {msg}")
        self.statusBar().showMessage(f"{feature} in maintenance", 5000)
        if feature == "dashboard":
            self._dash_ok = False
        if feature == "architecture":
            self._arch_ok = False
            self.chk.setEnabled(False)


def run_gui() -> int:
    """Abre a janela principal do ARAOS."""
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    pal = QPalette()
    pal.setColor(QPalette.ColorRole.Window, QColor(30, 30, 30))
    pal.setColor(QPalette.ColorRole.WindowText, QColor(200, 200, 200))
    pal.setColor(QPalette.ColorRole.Base, QColor(25, 25, 25))
    pal.setColor(QPalette.ColorRole.AlternateBase, QColor(53, 53, 53))
    pal.setColor(QPalette.ColorRole.ToolTipBase, QColor(200, 200, 200))
    pal.setColor(QPalette.ColorRole.ToolTipText, QColor(200, 200, 200))
    pal.setColor(QPalette.ColorRole.Text, QColor(200, 200, 200))
    pal.setColor(QPalette.ColorRole.Button, QColor(53, 53, 53))
    pal.setColor(QPalette.ColorRole.ButtonText, QColor(200, 200, 200))
    app.setPalette(pal)

    win = MainWindow()
    win.show()
    return app.exec()
