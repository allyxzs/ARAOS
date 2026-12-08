"""ARAOS 1.0 — monitoramento do sistema e auto-remediação."""
from araos.config import Settings
from araos.monitor import SystemSampler
from araos.remediation import AutoExecutor, CodeGenerator

__version__ = "1.0.0"
__all__ = ["Settings", "SystemSampler", "CodeGenerator", "AutoExecutor", "__version__"]
