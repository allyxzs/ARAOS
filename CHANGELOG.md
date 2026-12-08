# Changelog — ARAOS

Todas as mudanças relevantes do projeto, em ordem cronológica inversa.

## 1.0.0 — 2026-12-08

A primeira versão estável: o BETA 037 vira um projeto multiplataforma,
organizado em pacote, com CLI headless, testes reais e CI de verdade.

### Multiplataforma

- O ARAOS agora roda em **Linux, macOS e Windows**. O código específico
  de Windows (`winshell`, lixeira) é guardado por plataforma: fora do
  Windows o import é opcional e a regra de lixeira é descartada pelo
  worker em vez de quebrar.
- `winshell` virou dependência condicional (`sys_platform == 'win32'`)
  no `pyproject.toml` e no `requirements.txt`.
- `python araos.py` continua funcionando sem instalar o pacote (launcher
  fino que insere `src/` no `sys.path`).

### Arquitetura

- Layout `src/`: `araos.config` (Settings), `araos.monitor`
  (SystemSampler sem Qt), `araos.rules` (regras puras), `araos.remediation`
  (CodeGenerator + AutoExecutor), `araos.worker` (MonitorWorker com Qt),
  `araos.app` (MainWindow), `araos.cli` (CLI headless).
- `SystemSampler`: snapshot em dict serializável (CPU, memória, disco,
  rede, uptime, top 5 processos), histórico em `deque` com `maxlen`,
  aquecimento do `cpu_percent` descartado no `__init__` e taxas de rede
  calculadas a partir dos contadores anteriores.
- Dependências injetáveis no sampler para facilitar mock nos testes.

### CLI

- Novo comando `araos snapshot [--pretty]`: imprime um snapshot em JSON.
- Novo comando `araos doctor`: verifica Python, psutil, plataforma,
  PyQt6 e diretórios graváveis; sai 0 quando o núcleo está saudável.
- Novo comando `araos gui` (padrão sem subcomando): abre a janela.
- Flag `--version`: imprime `ARAOS 1.0.0`.
- O núcleo da CLI não importa Qt: `snapshot` e `doctor` rodam headless,
  sem display e sem PyQt6 instalado.

### Segurança

- `AutoExecutor.run()` agora tem `timeout` (30 s), registra cada
  execução em `work_dir/audit.jsonl` (timestamp, descrição, ok, saída
  truncada a 500 caracteres) e aceita `dry_run=True` (não executa).
- A remediação continua pedindo confirmação na GUI: o Architecture Mode
  só propõe ações; nada roda sem o usuário clicar em **Confirm**.

### Correções

- **Worker corrigido:** o `QTimer` era criado no `__init__`, antes do
  `moveToThread` — agora é criado em `start()`, chamado via
  `thread.started`, e o backoff de 60 s foi preservado.
- **Regra de CPU corrigida:** o BETA 037 só observava `chrome.exe`;
  agora qualquer processo acima do limiar dispara a regra (com filtro
  opcional `watched_processes`).
- **`anim.gif` ausente não deixa mais um espaço vazio:** o widget só é
  criado se o arquivo existir.
- Removidos imports não usados (`pyautogui`, `json`, `os`, `shutil`,
  `time`) — `pyautogui` também saiu do `requirements.txt`.
- Título da janela: `ARAOS 1.0`.

### Testes / CI

- Suíte real com pytest (sem Qt, sem display): monitor, regras,
  remediação, configuração e CLI.
- CI reescrita: matriz Ubuntu + Windows × Python 3.11 e 3.12, com
  `ruff check`, `pytest -q`, smoke test `python araos.py snapshot`
  (Linux) e `python araos.py doctor`.
- `pyproject.toml` com layout `src`, script `araos` e dependências de
  desenvolvimento.

## 0.37 BETA — 2025-07-15

- Primeira versão pública: monitoramento ao vivo (CPU, memória, disco),
  gráficos em tempo real com Matplotlib, Code Creator com editor e
  console, Architecture Mode com auto-remediação e scripts gerados
  automaticamente. Arquivo único `araos.py`, só Windows, sem testes.
