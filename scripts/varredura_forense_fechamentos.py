"""Aplica os fechamentos de dossiê (research/varredura_forense/fechamentos/<id_sugerido>.json) ao registro de achados e aos
dossiês gerados por scripts/varredura_forense_registro.py. Rodar SEMPRE depois do registro (que regrava os esqueletos):
  - registro_de_achados.csv/.parquet: coluna status passa a ser o status final do fechamento; status_sugerido guarda o anterior;
  - dossies/<id>.md: acrescenta a seção "Fechamento" com reprodução, artefatos testados, hipóteses, controles e o que falta;
  - titulo_corrigido (opcional no JSON): quando o fechamento mostrou que o título do achado afirma algo que não se sustenta,
    o registro passa a trazer o título corrigido e guarda o anterior em titulo_original; o dossiê mostra os dois.
Idempotente (a seção é reescrita a partir do marcador). Sinalização não é acusação."""
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'relatorios' / 'verificacoes' / 'varredura_forense'
FECH = ROOT / 'research' / 'varredura_forense' / 'fechamentos'
CSV = dict(sep=';', decimal=',', encoding='utf-8-sig', index=False)
STATUS = {'EXPLICADO', 'ARTEFATO', 'PLAUSIVEL-EXPLICAVEL', 'INEXPLICADO', 'NAO_TESTAVEL'}
MARCA = '\n## 9. Fechamento (verificação adversarial)\n'


def _t(x):
    return str(x).replace('|', '/').replace('\n', ' ').strip()


def texto(f):
    rep = f.get('reproducao') or {}
    art = '\n'.join(f"| {_t(a.get('hipotese'))} | {_t(a.get('teste'))} | {_t(a.get('resultado'))} |" for a in f.get('artefatos_testados') or [])
    hip = '\n'.join(f"| {_t(h.get('hipotese'))} | {_t(h.get('previsao'))} | {_t(h.get('o_que_os_dados_mostram'))} | "
                    f"{'sim' if h.get('sustenta') else 'não'} |" for h in f.get('hipoteses') or [])
    return f"""{MARCA}
**Status final: {f['status_final']}** (antes: {f.get('status_anterior', '-')}). Fechado por verificação independente do número e das
hipóteses; sinalização não é acusação.

{f.get('resumo', '')}

### Reprodução
- Número principal: {_t(rep.get('numero_principal', ''))}
- Refeito: {_t(rep.get('refeito', ''))} — {'bateu' if rep.get('bateu') else 'NÃO bateu'}
- Como: {_t(rep.get('como', ''))}

### Artefatos testados
| Hipótese de artefato | Teste | Resultado |
|---|---|---|
{art}

### Hipóteses concorrentes
| Hipótese | Previsão | O que os dados mostram | Sustenta |
|---|---|---|---|
{hip}

### Controles
{f.get('controles', '')}

### Materialidade
{f.get('materialidade', '')}

### O que falta para resolver
{f.get('o_que_falta', '')}

### Não conferido
{f.get('nao_conferido', '')}

Altera algo publicado? {'sim' if f.get('altera_publicado') else 'não'}. Errata: {f.get('errata') or 'não se aplica'}.
{titulo_novo(f)}"""


def titulo_novo(f):
    if not f.get('titulo_corrigido'):
        return ''
    return (f"\nTítulo corrigido depois do fechamento ({f.get('titulo_corrigido_origem', 'a partir da errata')}): "
            f"**{f['titulo_corrigido']}**. O título no alto deste dossiê é o original.\n")


def main():
    reg = pd.read_csv(OUT / 'registro_de_achados.csv', sep=';', decimal=',', encoding='utf-8-sig')
    if 'fechado' not in reg:
        reg['fechado'] = False
    reg['errata'] = reg['errata'].fillna('').astype(str)        # coluna vazia é lida como número
    reg['altera_publicado'] = reg['altera_publicado'].fillna(False).astype(bool)
    if 'titulo_original' not in reg:
        reg['titulo_original'] = ''
    reg['titulo_original'] = reg['titulo_original'].fillna('').astype(str)
    n = 0
    for p in sorted(FECH.glob('*.json')):
        f = json.loads(p.read_text(encoding='utf-8'))
        assert f.get('status_final') in STATUS, f'{p.name}: status_final inválido: {f.get("status_final")}'
        m = reg.id_sugerido == f['id_sugerido']
        if m.sum() != 1:
            print('SEM LINHA ÚNICA NO REGISTRO:', p.name, int(m.sum()))
            continue
        i = reg.index[m][0]
        reg.loc[i, 'status_sugerido'] = f.get('status_anterior') or reg.loc[i, 'status']
        reg.loc[i, 'status'] = f['status_final']
        reg.loc[i, 'fechado'] = True
        if not str(reg.loc[i, 'efeito']).startswith('Fechamento: '):
            reg.loc[i, 'efeito'] = f"Fechamento: {f.get('resumo', '')} | Antes do fechamento: {reg.loc[i, 'efeito']}"
        reg.loc[i, 'altera_publicado'] = bool(f.get('altera_publicado'))
        reg.loc[i, 'errata'] = f.get('errata') or ''
        if f.get('titulo_corrigido') and reg.loc[i, 'titulo'] != f['titulo_corrigido']:
            reg.loc[i, 'titulo_original'] = reg.loc[i, 'titulo']
            reg.loc[i, 'titulo'] = f['titulo_corrigido']
        d = OUT / 'dossies' / f"{reg.loc[i, 'id']}.md"
        d.write_text(d.read_text(encoding='utf-8').split(MARCA)[0].rstrip('\n') + '\n' + texto(f), encoding='utf-8')
        n += 1
        print(reg.loc[i, 'id'], f['id_sugerido'], reg.loc[i, 'status_sugerido'], '->', f['status_final'])
    reg.to_csv(OUT / 'registro_de_achados.csv', **CSV)
    reg.to_parquet(OUT / 'registro_de_achados.parquet', index=False)
    print('fechamentos aplicados:', n, '|', reg.status.value_counts().to_dict())


if __name__ == '__main__':
    main()
