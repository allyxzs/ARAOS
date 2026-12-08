<div align="center">
  <img src="assets/logo.svg" width="560" alt="ARAOS 1.0 — Self-Healing Desktop">
  <p><strong>🧠 O computador que cuida de si mesmo.</strong></p>
  <p>Monitoramento ao vivo, gráficos em tempo real e auto-remediação com a sua permissão — agora multiplataforma, com CLI headless e testes de verdade.</p>
  <p>
    <img src="https://img.shields.io/badge/vers%C3%A3o-1.0.0-7c4dff?style=flat-square" alt="versão 1.0.0">
    <img src="https://img.shields.io/badge/Python-3.10%2B-3776ab?style=flat-square&logo=python&logoColor=white" alt="Python 3.10+">
    <img src="https://img.shields.io/badge/licen%C3%A7a-MIT-00c853?style=flat-square" alt="licença MIT">
    <img src="https://github.com/allyxzs/ARAOS/actions/workflows/test.yml/badge.svg" alt="CI">
  </p>
</div>

---

## ✨ O que é o ARAOS?

O ARAOS observa o seu computador — CPU, memória, disco e rede — e, quando algo sai do trilho, **escreve o remédio e pede a sua bênção antes de aplicar**. Um processo devorando CPU? Uma pasta temporária inchada? O ARAOS detecta, gera o script de correção e deixa a decisão final com você, no modo Architecture. Nada roda por trás das suas costas: cada execução fica registrada em `audit.jsonl`.

> 🩺 **Pense nele como um médico de plantão para o seu PC:** monitora sem parar, diagnostica sozinho e só opera com consentimento.

![Prévia ilustrativa do painel](assets/dashboard.svg)

## 🔄 O que mudou na 1.0

O BETA 037 era um arquivo único, só Windows, sem testes. A 1.0 é outra história:

| Antes (BETA 037) | Depois (1.0) |
| --- | --- |
| Arquivo único `araos.py` | Pacote organizado em `src/araos/` |
| Só Windows (`winshell` sem guarda) | Linux, macOS e Windows |
| Regra de CPU só olhava `chrome.exe` | Qualquer processo acima do limiar |
| `QTimer` criado antes do `moveToThread` (bug) | Timer criado dentro da thread do worker |
| Sem CLI — só a janela gráfica | `snapshot`, `doctor` e `gui` no terminal |
| Sem testes (`"No tests defined, skipping"`) | Suíte pytest real, sem display e sem Qt |
| CI de faz-de-conta | Matriz Ubuntu + Windows × Python 3.11 e 3.12 |
| `anim.gif` ausente deixava buraco na tela | Widget só aparece se o arquivo existir |
| `pyautogui` nas dependências sem uso | Removido |

## 🧰 Recursos

| Recurso | O que faz |
| --- | --- |
| **Dashboard ao vivo** | Barras de CPU, memória e disco + 4 gráficos em tempo real (com overlay de FPS), rede e uptime |
| **Code Creator** | Editor de scripts com console integrado — New, Open, Save e Run |
| **Architecture Mode** | O worker propõe remediações; você confirma ou rejeita cada uma |
| **Regra de CPU** | Mata processos acima do limiar (padrão 80%) |
| **Regra de memória** | Mata processos com RSS acima do limiar (padrão 500 MB) |
| **Limpeza de temporários** | Limpa a pasta temp a cada 60 s (configurável) |
| **Lixeira (Windows)** | Esvazia a lixeira a cada 300 s — só no Windows |
| **CLI headless** | `snapshot` e `doctor` rodam sem display e sem PyQt6 |
| **Auditoria** | Toda execução registrada em `audit.jsonl` |

## 🏗️ Como funciona

```mermaid
flowchart LR
    A[CLI ou GUI] --> B[SystemSampler]
    B --> C[Regras]
    C --> D[CodeGenerator]
    D --> E[Você confirma?]
    E -->|Sim| F[AutoExecutor]
    E -->|Não| G[Descartada]
    F --> H[audit.jsonl]
```

1. **Amostra:** o `SystemSampler` coleta CPU, memória, disco, rede e os 5 processos mais pesados.
2. **Avalia:** as regras comparam o snapshot com os limiares e propõem ações.
3. **Gera:** o `CodeGenerator` produz o script de remediação a partir dos templates originais.
4. **Confirma:** na GUI, a ação entra na lista de pendentes — nada executa sem o seu **Confirm**.
5. **Audita:** cada execução (ok ou falha) é registrada em `audit.jsonl`.

## 🖼️ Interface

![Screenshot do ARAOS](screenshot.png)

## 📦 Instalação

Requer Python **3.10+**.

```bash
git clone https://github.com/allyxzs/ARAOS.git
cd ARAOS
python -m venv .venv
source .venv/bin/activate   # no Windows: .venv\Scripts\activate

# Opção A — dependências diretas:
pip install -r requirements.txt

# Opção B — instala o pacote (recomendado, cria o comando `araos`):
pip install -e .
```

## 🚀 Uso

```bash
python araos.py            # abre a janela gráfica (padrão)
python araos.py gui        # o mesmo, explícito
python araos.py snapshot   # um snapshot do sistema em JSON
python araos.py snapshot --pretty
python araos.py doctor     # verifica o ambiente e imprime um relatório
python araos.py --version  # ARAOS 1.0.0

# Depois de `pip install -e .`, o comando direto também funciona:
araos snapshot
araos doctor
```

Exemplo de `snapshot`:

```json
{
  "cpu_percent": 12.5,
  "memory_percent": 61.2,
  "memory_used_mb": 9841.0,
  "disk_percent": 73.0,
  "net_sent_kbps": 128.4,
  "net_recv_kbps": 96.1,
  "uptime_s": 15153.0,
  "top_processes": [
    {"name": "firefox", "pid": 1234, "cpu_percent": 8.2, "memory_mb": 812.5}
  ]
}
```

## ⚙️ Configuração

Os limiares e intervalos podem ser ajustados por variáveis de ambiente:

| Variável | Padrão | O que controla |
| --- | --- | --- |
| `ARAOS_CPU_THRESHOLD` | `80.0` | % de CPU que dispara a regra de processo |
| `ARAOS_MEM_THRESHOLD_MB` | `500` | RSS em MB que dispara a regra de memória |
| `ARAOS_TEMP_INTERVAL_S` | `60` | Intervalo da limpeza de temporários (s) |
| `ARAOS_RECYCLE_INTERVAL_S` | `300` | Intervalo do esvaziamento da lixeira (s) |

Também é possível salvar e carregar as configurações em JSON com `Settings.save()` / `Settings.load()` — o diretório de trabalho padrão é `~/.araos`.

## 🔒 Segurança

- **Nada é executado sem confirmação:** no modo Architecture, cada remediação proposta espera o seu clique em **Confirm**. Rejeitar descarta a ação.
- **Auditoria total:** cada execução vai para `audit.jsonl` (timestamp, descrição, sucesso e saída truncada a 500 caracteres). Leia com `AutoExecutor.audit_log()`.
- **Timeout de 30 s:** scripts de remediação não podem travar o ARAOS.
- **Dry-run:** `AutoExecutor.run(..., dry_run=True)` mostra o que aconteceria sem executar nada.
- **Escopo limitado:** os scripts gerados só matam o processo que estourou o limiar ou limpam pastas temporárias e a lixeira — não há comandos arbitrários.
- **Lixeira só no Windows:** fora dele a regra é descartada pelo worker, e gerar o template levanta `RuntimeError`.

## 🗂️ Estrutura do projeto

```text
araos.py                 launcher fino (python araos.py funciona sem instalar)
src/araos/
  __init__.py            versão 1.0.0 e exports públicos
  config.py              Settings (padrões, env ARAOS_*, JSON)
  monitor.py             SystemSampler (sem Qt, testável)
  rules.py               regras puras -> lista de Action
  remediation.py         CodeGenerator + AutoExecutor (audit.jsonl)
  worker.py              MonitorWorker com Qt (timer corrigido)
  app.py                 MainWindow: Dashboard, Code Creator, Architecture
  cli.py                 snapshot / doctor / gui / --version (sem Qt)
tests/                   pytest sem display e sem Qt
assets/                  logo.svg, dashboard.svg (prévias ilustrativas)
screenshot.png           captura real da interface
```

## ✅ Testes

```bash
pip install -e ".[dev]"
pytest -q
ruff check src/ tests/
python araos.py doctor
```

A suíte cobre o sampler (chaves, faixas, histórico, taxa de rede, top 5 por CPU, aquecimento do `cpu_percent`), as regras (limiares, intervalos, filtro `watched_processes`, lixeira fora do Windows), a remediação (templates, execução, auditoria, dry-run, timeout), a configuração (padrões, env, save/load) e a CLI (`--version`, `snapshot`, `doctor`, e a garantia de que importar a CLI não puxa o PyQt6).

## 🗺️ Roadmap

- Perfis de remediação por aplicativo (ex.: só observar navegadores)
- Histórico persistente com gráficos de longo prazo
- Notificações quando uma regra dispara
- Empacotamento como aplicativo instalável

## 📄 Licença

MIT — veja [LICENSE](LICENSE).
