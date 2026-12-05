"""Baixa os dados de La Liga (PD) e Premier League (PL) do football-data.org e grava os JSON que o site lê.
Arquivos gerados na raiz do repositório (um conjunto por liga):
  jogos-pd.json  classificacao-pd.json  artilharia-pd.json  elencos-pd.json  gols-pd.json   (e o mesmo com -pl)
Chave da API: variável de ambiente FOOTBALL_DATA_KEY (secret do GitHub). Plano grátis: 10 pedidos por minuto.

Uso:
  python scripts/atualizar_dados.py jogos   -> só os jogos das duas ligas (rápido, ~15 s: é o que traz o placar ao vivo)
  python scripts/atualizar_dados.py resto   -> classificação, artilharia, elencos e gols (lento)
  python scripts/atualizar_dados.py         -> tudo, como antes"""
import json, os, sys, time, urllib.request, urllib.error

KEY = os.environ.get('FOOTBALL_DATA_KEY', '')
BASE = 'https://api.football-data.org/v4'
SEASON = '2026'
LIGAS = {'pd': 'PD', 'pl': 'PL'}
GOLS_POR_RODADA = 4   # quantos jogos novos buscar por execução (para ficar abaixo do limite de pedidos)
MODO = sys.argv[1] if len(sys.argv) > 1 else 'tudo'

if not KEY:
    sys.exit('Defina o secret FOOTBALL_DATA_KEY no GitHub.')

def get(path):
    req = urllib.request.Request(BASE + path, headers={'X-Auth-Token': KEY, 'X-Unfold-Goals': 'true'})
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

# nunca grava um jogo "para trás" (ex.: FINISHED -> TIMED): a API às vezes devolve uma cópia velha
ORDEM = {'SCHEDULED': 0, 'TIMED': 0, 'IN_PLAY': 1, 'LIVE': 1, 'PAUSED': 1, 'FINISHED': 2}
def sem_regredir(velho, novo):
    if not novo or not velho: return novo
    ant = {m.get('id'): m for m in velho.get('matches', [])}
    for i, m in enumerate(novo.get('matches', [])):
        o = ant.get(m.get('id'))
        if o and ORDEM.get(o.get('status'), -1) > ORDEM.get(m.get('status'), 99) and m.get('status') in ORDEM:
            print('mantido (dado voltou atrás):', m.get('id'), o.get('status'), '<-', m.get('status'))
            novo['matches'][i] = o
    return novo

# 1) jogos das duas ligas primeiro e juntos: é o que traz placar/status ao vivo, então sai rápido e na mesma hora
if MODO in ('jogos', 'tudo'):
    for i, (lg, cod) in enumerate(LIGAS.items()):
        if i: time.sleep(7)
        salvar(f'jogos-{lg}.json', sem_regredir(lido(f'jogos-{lg}.json', None), get(f'/competitions/{cod}/matches?season={SEASON}')))

# 2) o resto (muda pouco): classificação, artilharia, elencos e quem marcou
if MODO in ('resto', 'tudo'):
    if MODO == 'tudo': time.sleep(7)
    for lg, cod in LIGAS.items():
        salvar(f'classificacao-{lg}.json', get(f'/competitions/{cod}/standings?season={SEASON}')); time.sleep(7)
        salvar(f'artilharia-{lg}.json', get(f'/competitions/{cod}/scorers?season={SEASON}&limit=50')); time.sleep(7)
        salvar(f'elencos-{lg}.json', get(f'/competitions/{cod}/teams?season={SEASON}')); time.sleep(7)

        # gols.json: quem marcou em cada jogo (alguns jogos novos por execução, os mais recentes primeiro)
        jogos = lido(f'jogos-{lg}.json', None)
        if jogos:
            gols = lido(f'gols-{lg}.json', {})
            fim = sorted([m for m in jogos.get('matches', []) if m.get('status') == 'FINISHED' and str(m['id']) not in gols],
                         key=lambda m: m.get('utcDate', ''), reverse=True)[:GOLS_POR_RODADA]
            for m in fim:
                det = get(f"/matches/{m['id']}"); time.sleep(7)
                print('gols', m['id'], 'resposta:', 'sem resposta' if not det else 'goals=' + str(det.get('goals', 'AUSENTE'))[:80])
                if det and isinstance(det.get('goals'), list):
                    gols[str(m['id'])] = [g['scorer']['name'] for g in det['goals'] if g.get('type') != 'OWN' and g.get('scorer')]
            salvar(f'gols-{lg}.json', gols)
