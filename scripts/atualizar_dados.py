"""Baixa os dados de La Liga (PD) e Premier League (PL) do football-data.org e grava os JSON que o site lê.
Arquivos gerados na raiz do repositório (um conjunto por liga):
  jogos-pd.json  classificacao-pd.json  artilharia-pd.json  elencos-pd.json  gols-pd.json   (e o mesmo com -pl)
Chave da API: variável de ambiente FOOTBALL_DATA_KEY (secret do GitHub). Plano grátis: 10 pedidos por minuto."""
import json, os, sys, time, urllib.request, urllib.error

KEY = os.environ.get('FOOTBALL_DATA_KEY', '')
BASE = 'https://api.football-data.org/v4'
SEASON = '2026'
LIGAS = {'pd': 'PD', 'pl': 'PL'}
GOLS_POR_RODADA = 4   # quantos jogos novos buscar por execução (para ficar abaixo do limite de pedidos)

if not KEY:
    sys.exit('Defina o secret FOOTBALL_DATA_KEY no GitHub.')

def get(path):
    req = urllib.request.Request(BASE + path, headers={'X-Auth-Token': KEY})
    for _ in range(3):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 429:
                time.sleep(65); continue
            print('erro', e.code, path); return None
        except Exception as e:
            print('falha', path, e); time.sleep(5)
    return None

def salvar(nome, dados):
    if dados is None: return
    with open(nome, 'w', encoding='utf8') as f:
        json.dump(dados, f, ensure_ascii=False, separators=(',', ':'))
    print('ok', nome)

def lido(nome, padrao):
    try:
        with open(nome, encoding='utf8') as f: return json.load(f)
    except Exception: return padrao

for lg, cod in LIGAS.items():
    jogos = get(f'/competitions/{cod}/matches?season={SEASON}'); salvar(f'jogos-{lg}.json', jogos); time.sleep(7)
    salvar(f'classificacao-{lg}.json', get(f'/competitions/{cod}/standings?season={SEASON}')); time.sleep(7)
    salvar(f'artilharia-{lg}.json', get(f'/competitions/{cod}/scorers?season={SEASON}&limit=50')); time.sleep(7)
    salvar(f'elencos-{lg}.json', get(f'/competitions/{cod}/teams?season={SEASON}')); time.sleep(7)

    # gols.json: quem marcou em cada jogo (alguns jogos novos por execução, os mais recentes primeiro)
    if jogos:
        gols = lido(f'gols-{lg}.json', {})
        fim = sorted([m for m in jogos.get('matches', []) if m.get('status') == 'FINISHED' and str(m['id']) not in gols],
                     key=lambda m: m.get('utcDate', ''), reverse=True)[:GOLS_POR_RODADA]
        for m in fim:
            det = get(f"/matches/{m['id']}"); time.sleep(7)
            if det and isinstance(det.get('goals'), list):
                gols[str(m['id'])] = [g['scorer']['name'] for g in det['goals'] if g.get('type') != 'OWN' and g.get('scorer')]
        salvar(f'gols-{lg}.json', gols)
