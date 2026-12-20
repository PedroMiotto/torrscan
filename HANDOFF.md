# HANDOFF — torrscan (MVP)

## Estado atual

MVP concluído e validado localmente: **68 testes passando** e `ruff check .` limpo.

- `torrscan/parser.py`: leitura segura de `.torrent` (limite configurável, leitura limitada a `max_size + 1`), validação estrita de bencode, extração de metadados, `info_hash` v1/v2, híbrido/BEP 52 e sinalização de caminhos suspeitos (`..`, drive letters, absolutos/UNC).
- `torrscan/rules.py`: triagem estática determinística (executáveis, scripts, imagens de disco, extensão dupla, RTLO, controles bidi, sufixos `.`/espaço e contexto mídia + executável/script), score 0–100 e risco `SEGURO`/`ATENÇÃO`/`ALTO_RISCO`.
- `torrscan/reporter.py`: saída rich compacta (80–100 colunas), badge de risco, tabela com caminhos truncados e saída `--json` ordenada/ASCII-safe. Texto rich é imune a markup vindo do torrent.
- `torrscan/cli.py`: `torrscan arquivo.torrent` com `--json`, `--max-bytes` e `--version`; 100% offline; exit codes `0/1/2/3`.
- `tests/`: parser, regras, CLI e reporter, incluindo caminhos Windows (UNC/drive), arquivo inexistente, diretório, bencode corrompido, limites de tamanho, markup e consistência texto × JSON.

## Achados da auditoria corrigidos

- Leitura de arquivo agora usa `read(max_size + 1)` para evitar consumo excessivo em caso de crescimento após `stat`.
- Células rich (regra, caminho, motivo) convertidas para `Text`, evitando interpretação de markup em nomes maliciosos.
- Relatórios de erro alinhados: rich exibe apenas `ERRO`; JSON retorna `ok: false`, `risk_level: null`, `torrent: null` e `findings: []`.
- `scan_meta` incluído no bloco de tratamento de erros da CLI para garantir exit code `3` em falhas inesperadas.
- Cobertura adicionada para caminhos UNC/drive do Windows, arquivo inexistente/diretório e divergências texto × JSON.

## Limitações conhecidas

- Análise apenas estática dos metadados; não valida conteúdo, `pieces`, assinaturas ou reputação.
- O layout rich trunca visualmente caminhos longos (o JSON preserva o caminho completo).
- Sem cache, configuração persistente ou internacionalização.

## Próximos passos — Fase 3 (`--vt` opcional)

1. Adicionar flag `--vt` desativada por padrão, mantendo o modo padrão 100% offline e sem importar cliente HTTP no fluxo normal.
2. Ler credencial apenas de variável de ambiente (`VT_API_KEY`), nunca de argumento/URL/log.
3. Consultar apenas por hash (`info_hash` v1/v2), sem upload do `.torrent`; aplicar timeout, limite de taxa/retry e cache local opcional.
4. Mapear detections em `Finding` adicionais (ex.: `VT_DETECTION`) sem apagar achados locais; definir política de score/risco e de falha de rede (não alterar exit code de risco, ou registrar `warnings`).
5. Testar com HTTP mockado: sucesso, 404 sem detecções, 429/timeout, chave ausente e garantia de zero chamadas de rede sem `--vt`.
6. Atualizar `--help` e este HANDOFF ao finalizar a fase.

## Comandos

```powershell
pip install -e .
pytest
ruff check .
```
