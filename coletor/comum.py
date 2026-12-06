"""Modelos, normalização, validação e gravação do coletor.

Regra do dono: nunca inventar preço. Todo preço tem loja, fonte, data/hora e,
se for encarte, validade (`ate`). Sem casamento claro com um item, não entra.
"""
import datetime as dt
import json
import re
import time
import unicodedata
import urllib.robotparser
from pathlib import Path
from urllib.parse import urlparse

import requests

RAIZ = Path(__file__).resolve().parent.parent
DATA = RAIZ / 'data'
ITENS = json.loads((Path(__file__).resolve().parent / 'itens.json').read_text(encoding='utf-8'))
IDS_ITENS = {i['id'] for i in ITENS}

LOJAS = ['Savegnago', 'Atacadão', 'Mialich', 'Paulistão Atacadista', 'Assaí']
ENCARTE = {'Mialich', 'Paulistão Atacadista', 'Assaí'}
CANAIS = set(LOJAS) | {'ML'}

UA = 'MercadoColetor/1.0 (uso pessoal, sem revenda; coleta lenta, 1 requisição a cada 1,5 s)'
PAUSA = 1.5


class MotivoErro(Exception):
    """Falha esperada de uma loja; a mensagem vai para data/status.json."""


def norm(s):
    return unicodedata.normalize('NFD', str(s or '')).encode('ascii', 'ignore').decode().lower()


def slug(s):
    return re.sub(r'[^a-z0-9]+', '-', norm(s)).strip('-')


def num(s):
    return float(str(s).replace(',', '.'))


# ---------- quantidade: mesma regra do app (MercadoLogica.parseQtd) ----------
def parse_qtd(txt, un):
    t = norm(txt)
    if un == 'kg':
        m = re.search(r'(\d+(?:[.,]\d+)?)\s*kg\b', t)
        if m:
            return num(m.group(1))
        m = re.search(r'(\d+)\s*g\b', t)
        return int(m.group(1)) / 1000 if m else None
    if un == 'L':
        m = re.search(r'(\d+(?:[.,]\d+)?)\s*(?:l|lt|litros?)\b', t)
        if m:
            return num(m.group(1))
        m = re.search(r'(\d+)\s*ml\b', t)
        return int(m.group(1)) / 1000 if m else None
    if un == 'rolo':
        m = re.search(r'(\d+)\s*rolos?\b', t)
        if m:
            return int(m.group(1))
        m = re.search(r'(?:kit|c/|com|pack|leve)\s*(?:c/|com)?\s*(\d+)\b', t)
        return int(m.group(1)) if m else None
    m = re.search(r'(\d+)\s*(?:un|und|unid|unidades?)\b', t)
    if m:
        return int(m.group(1))
    m = re.search(r'(?:kit|c/|com|pack|caixa)\s*(?:c/|com)?\s*(\d+)\b', t)
    if m:
        return int(m.group(1))
    return 1


def casa(nome, item):
    """Produto casa com o item quando tem todas as palavras de `inclui` e nenhuma de `exclui`."""
    n = norm(nome)
    toks = set(re.findall(r'[a-z0-9]+', n))
    if any(t not in toks for t in item['inclui']):
        return False
    return not any(e in n for e in item.get('exclui', []))


# ---------- rede: pausa entre pedidos, identificação e robots.txt ----------
_ultimo = [0.0]
_robots = {}


def permitido(url):
    host = urlparse(url).netloc
    if host not in _robots:
        rp = urllib.robotparser.RobotFileParser()
        try:
            r = requests.get(f'https://{host}/robots.txt', headers={'User-Agent': UA}, timeout=20)
            rp.parse(r.text.splitlines() if r.status_code == 200 else [])
        except requests.RequestException:
            rp.parse([])
        _robots[host] = rp
    return _robots[host].can_fetch(UA, url)


def pedir(metodo, url, **kw):
    if not permitido(url):
        raise MotivoErro(f'robots.txt não permite {urlparse(url).path}')
    espera = PAUSA - (time.time() - _ultimo[0])
    if espera > 0:
        time.sleep(espera)
    kw.setdefault('timeout', 40)
    kw.setdefault('headers', {})['User-Agent'] = UA
    try:
        r = requests.request(metodo, url, allow_redirects=True, **kw)
    finally:
        _ultimo[0] = time.time()
    r.raise_for_status()
    return r


# ---------- remessa: formato já usado pelo app ----------
def remessa(canal, ofertas, fonte, agora, ate=None):
    r = {'id': f"{slug(canal)}-{agora.strftime('%Y-%m-%d-%H%M')}", 'canal': canal,
         'quando': agora.strftime('%Y-%m-%dT%H:%M'), 'fonte': fonte, 'ofertas': ofertas}
    if ate:
        r['ate'] = ate
    return r


def validar(r):
    """Devolve a remessa só com ofertas válidas. Descarta o resto sem parar a coleta."""
    if r['canal'] not in CANAIS:
        raise MotivoErro(f"canal inválido: {r['canal']}")
    if not re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d', r['quando']):
        raise MotivoErro('data da coleta inválida')
    if r['canal'] in ENCARTE and not re.fullmatch(r'\d{4}-\d\d-\d\d', r.get('ate') or ''):
        raise MotivoErro('encarte sem validade')
    boas = []
    for o in r['ofertas']:
        item, desc, preco, qtd = o[0], o[1], o[2], o[3]
        if item not in IDS_ITENS:
            continue
        if not (isinstance(preco, (int, float)) and preco > 0):
            continue
        if not (isinstance(qtd, (int, float)) and qtd > 0):
            continue
        boas.append(o)
    r['ofertas'] = boas
    return r


def gravar(remessas, status):
    """Acrescenta as remessas novas ao histórico. Nunca apaga preço antigo."""
    DATA.mkdir(exist_ok=True)
    caminho = DATA / 'precos.json'
    atual = json.loads(caminho.read_text(encoding='utf-8')) if caminho.exists() else []
    ids = {r['id'] for r in atual}
    novas = [r for r in remessas if r['ofertas'] and r['id'] not in ids]
    caminho.write_text(json.dumps(atual + novas, ensure_ascii=False, indent=1), encoding='utf-8')
    (DATA / 'status.json').write_text(json.dumps(status, ensure_ascii=False, indent=1), encoding='utf-8')
    return novas


def hoje_iso():
    return dt.date.today().isoformat()
