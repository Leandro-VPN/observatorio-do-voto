"""Consulta, abre ou mescla um PR pela API do GitHub (para máquina sem o gh instalado). O token vem do gerenciador de
credenciais do git e nunca é impresso.

Uso: github_pr.py lista | cria <arquivo_do_corpo.md> <título> | estado <nº> | merge <nº> <sha> | espera <sha> | log <sha> <saída>"""
import json
import subprocess
import sys
import urllib.error
import urllib.request

REPO = 'Leandro-VPN/observatorio-do-voto'
HEAD, BASE = 'varredura-forense-wip', 'main'


def token():
    r = subprocess.run(['git', 'credential', 'fill'], input='protocol=https\nhost=github.com\n\n', capture_output=True, text=True, timeout=60)
    for linha in r.stdout.splitlines():
        if linha.startswith('password='):
            return linha[len('password='):]
    raise SystemExit('sem credencial guardada para github.com')


def api(metodo, caminho, corpo=None):
    req = urllib.request.Request(f'https://api.github.com/repos/{REPO}{caminho}', method=metodo,
                                 data=json.dumps(corpo).encode('utf-8') if corpo is not None else None,
                                 headers={'Authorization': f'Bearer {token()}', 'Accept': 'application/vnd.github+json',
                                          'X-GitHub-Api-Version': '2022-11-28', 'User-Agent': 'git-pr-script'})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read().decode('utf-8'))
    except urllib.error.HTTPError as e:
        raise SystemExit(f'HTTP {e.code}: {e.read().decode("utf-8", "replace")[:600]}')


acao = sys.argv[1]
if acao == 'lista':
    prs = api('GET', f'/pulls?head=Leandro-VPN:{HEAD}&state=all')
    print([(p['number'], p['state'], p['draft'], p['html_url']) for p in prs])
elif acao == 'cria':
    corpo = open(sys.argv[2], encoding='utf-8').read()
    p = api('POST', '/pulls', {'title': sys.argv[3], 'head': HEAD, 'base': BASE, 'body': corpo, 'draft': False})
    print(p['number'], p['state'], p['draft'], p['html_url'])
elif acao == 'estado':
    p = api('GET', f'/pulls/{sys.argv[2]}')
    print({k: p[k] for k in ('state', 'draft', 'merged', 'mergeable', 'mergeable_state', 'commits', 'changed_files')}, p['head']['sha'][:7], p['base']['ref'])
    r = api('GET', f"/commits/{p['head']['sha']}/check-runs")
    print([(c['name'], c['status'], c['conclusion']) for c in r['check_runs']])
    w = api('GET', f"/actions/runs?head_sha={p['head']['sha']}")
    print([(x['name'], x['event'], x['status'], x['conclusion']) for x in w['workflow_runs']])
elif acao == 'merge':
    r = api('PUT', f'/pulls/{sys.argv[2]}/merge', {'merge_method': 'merge', 'sha': sys.argv[3]})
    print(r.get('merged'), r.get('sha', '')[:7], r.get('message'))
elif acao == 'runs':
    w = api('GET', f'/actions/runs?head_sha={sys.argv[2]}')
    print([(x['name'], x['event'], x['status'], x['conclusion']) for x in w['workflow_runs']])
elif acao == 'log':
    w = api('GET', f'/actions/runs?head_sha={sys.argv[2]}')
    for x in w['workflow_runs']:
        for j in api('GET', f"/actions/runs/{x['id']}/jobs")['jobs']:
            if j['conclusion'] != 'failure':
                continue
            req = urllib.request.Request(f"https://api.github.com/repos/{REPO}/actions/jobs/{j['id']}/logs",
                                         headers={'Authorization': f'Bearer {token()}', 'Accept': 'application/vnd.github+json',
                                                  'User-Agent': 'git-pr-script'})
            class SemRedirecionar(urllib.request.HTTPRedirectHandler):
                def redirect_request(self, *a, **k):
                    return None
            try:
                urllib.request.build_opener(SemRedirecionar).open(req, timeout=120)
                raise SystemExit('esperava redirecionamento')
            except urllib.error.HTTPError as e:
                destino = e.headers['Location']                   # endereço assinado e temporário: busca sem o cabeçalho de credencial
            with urllib.request.urlopen(destino, timeout=120) as r:
                open(sys.argv[3], 'wb').write(r.read())
            print(j['name'], [(s['name'], s['conclusion']) for s in j['steps']])
elif acao == 'espera':                                            # espera limitada (até 12 min) pelo fim das execuções do commit
    import time
    for _ in range(24):
        w = api('GET', f'/actions/runs?head_sha={sys.argv[2]}')['workflow_runs']
        if w and all(x['status'] == 'completed' for x in w):
            break
        time.sleep(30)
    print([(x['name'], x['event'], x['status'], x['conclusion']) for x in w])
    r = api('GET', f'/commits/{sys.argv[2]}/check-runs')
    print([(c['name'], c['status'], c['conclusion']) for c in r['check_runs']])
elif acao == 'checks':
    sha = sys.argv[2]
    r = api('GET', f'/commits/{sha}/check-runs')
    print([(c['name'], c['status'], c['conclusion']) for c in r['check_runs']])
