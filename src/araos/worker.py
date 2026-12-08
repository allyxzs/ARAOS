"""Worker de monitoramento em thread separada (PyQt6).

Correção do bug do BETA 037: o ``QTimer`` era criado no ``__init__``,
antes do ``moveToThread`` — um timer criado na thread principal não
dispara na thread do worker. Agora o timer é criado dentro de
:meth:`MonitorWorker.start`, chamado via ``thread.started``.
"""
from __future__ import annotations

import sys

from PyQt6.QtCore import QObject, QTimer, pyqtSignal, pyqtSlot

from araos.config import Settings
from araos.monitor import SystemSampler
from araos.remediation import CodeGenerator
from araos.rules import evaluate_rules


class MonitorWorker(QObject):
    """Amostra o sistema a cada 5 s e propõe remediações."""

    action_ready = pyqtSignal(str, str)
    error_signal = pyqtSignal(str)

    def __init__(
        self,
        settings: Settings | None = None,
        sampler: SystemSampler | None = None,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self.settings = settings or Settings()
        self.sampler = sampler or SystemSampler(history=self.settings.history)
        self.gen = CodeGenerator()
        self.state: dict = {"last_temp": 0, "last_recycle": 0}
        self.timer: QTimer | None = None

    @pyqtSlot()
    def start(self) -> None:
        """Cria o timer (já dentro da thread do worker) e inicia o ciclo."""
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._safe_check)
        self.timer.start(5000)

    @pyqtSlot()
    def stop(self) -> None:
        """Para o ciclo de verificação."""
        if self.timer is not None:
            self.timer.stop()

    def _safe_check(self) -> None:
        try:
            self.check()
        except Exception as exc:  # noqa: BLE001 - o worker não pode morrer
            self.error_signal.emit(str(exc))
            if self.timer is not None:
                self.timer.stop()
            QTimer.singleShot(60000, self._restart)

    def _restart(self) -> None:
        if self.timer is not None:
            self.timer.start()

    def check(self) -> None:
        """Um ciclo: snapshot, regras e emissão das ações propostas."""
        snapshot = self.sampler.snapshot()
        for action in evaluate_rules(snapshot, self.settings, self.state, self.gen):
            # A lixeira só existe no Windows; fora dele a regra propõe a
            # ação com código vazio e ela é descartada aqui.
            if action.kind == "cleanup_recycle" and sys.platform != "win32":
                continue
            self.action_ready.emit(action.description, action.code)
