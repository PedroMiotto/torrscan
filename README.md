# torrscan

Analisador de segurança estático e offline para arquivos `.torrent`, com
auditoria de trackers e consulta opcional ao VirusTotal (apenas hashes).

## Instalação

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

## Uso

Com o ambiente virtual ativado:

```powershell
torrscan .\arquivo.torrent
torrscan .\arquivo.torrent --json
```

Sem ativar o `.venv` (por exemplo, em uma aba nova do PowerShell), use o
executável diretamente:

```powershell
.\.venv\Scripts\torrscan.exe .\arquivo.torrent
.\.venv\Scripts\torrscan.exe .\arquivo.torrent --json
.\.venv\Scripts\torrscan.exe .\arquivo.torrent --strict-offline
```

### Modos

- `offline` (padrão): apenas análise local, sem acesso à rede.
- `strict-offline`: garante execução sem rede e é incompatível com `--vt`.
- `vt`: consulta opcional ao VirusTotal usando somente os hashes do torrent
  (requer `VT_API_KEY`).

### Códigos de saída

- `0`: `SEGURO`
- `1`: `ATENÇÃO`
- `2`: `ALTO_RISCO`
- `3`: erro de uso, leitura ou interpretação

## Desenvolvimento

```powershell
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m pytest -q
```
