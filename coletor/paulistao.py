"""Paulistão Atacadista: encarte em PDF com texto.

O texto simples sai fora de ordem, então cada preço é ligado ao produto mais próximo
pelas coordenadas das palavras. Preço só entra se o nome do produto estiver bem perto
e a oferta não tiver condição (leve/a partir de). Validade vem do topo do PDF.
"""
import datetime as dt
import io
import re

import pdfplumber

from .comum import MotivoErro, norm, parse_qtd, pedir

PDF_URL = 'https://imagens.savegnagoonline.com.br/paulistao-atacadista/Ribeirao_Preto.pdf'
CONDICOES = {'partir', 'leve', 'pague', 'acima'}


def validade(texto):
    m = re.search(r'v[aá]lidas? para o dia\s+(\d{2})/(\d{2})/(\d{4})', texto, re.I)
    if not m:
        return None
    return dt.date(int(m.group(3)), int(m.group(2)), int(m.group(1)))


def precos(palavras):
    """Preços montados de inteiro grande + vírgula + centavos. Devolve (valor, x, topo)."""
    out = []
    for w in palavras:
        if w['size'] < 15 or not w['text'].isdigit():
            continue
        # medido no PDF: vírgula e centavos se sobrepõem de 0 a 3 pt com o inteiro e a vírgula
        virgula = next((v for v in palavras if v['text'] == ',' and v['size'] >= 15
                        and -3 <= v['x0'] - w['x1'] <= 6 and abs(v['top'] - w['top']) <= 15), None)
        if not virgula:
            continue
        cent = next((c for c in palavras if c['text'].isdigit() and len(c['text']) == 2
                     and -2 <= c['x0'] - virgula['x0'] <= 12 and abs(c['top'] - w['top']) <= 15), None)
        if not cent:
            continue
        out.append((float(f"{w['text']}.{cent['text']}"), w['x0'], w['top']))
    return out


def coletar(itens, hoje, pdf_bytes=None):
    if pdf_bytes is None:
        pdf_bytes = pedir('GET', PDF_URL).content
    with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
        texto = (pdf.pages[0].extract_text() or '')
        ate = validade(texto)
        if not ate:
            raise MotivoErro('validade não encontrada no PDF')
        if ate < hoje:
            raise MotivoErro(f'encarte vencido em {ate.strftime("%d/%m")}')
        achados = []
        for pagina in pdf.pages:
            palavras = pagina.extract_words(extra_attrs=['size'])
            valores = precos(palavras)
            for item in itens:
                ancora = _ancora(palavras, item['pdf'])
                if not ancora:
                    continue
                # coluna do produto: a partir do nome, 110 pt para a direita; nome pode ter até 3 linhas
                coluna = [w for w in palavras if -5 <= w['x0'] - ancora['x0'] <= 110]
                if any(norm(w['text']) in CONDICOES and -8 <= w['top'] - ancora['top'] <= 40 for w in coluna):
                    continue
                perto = [(abs(p[2] - ancora['top']) + abs(p[1] - ancora['x0']), p) for p in valores
                         if -15 <= p[2] - ancora['top'] <= 60 and abs(p[1] - ancora['x0']) <= 110]
                if not perto:
                    continue
                _, (preco, x, top) = min(perto)
                linha = ' '.join(w['text'] for w in sorted(coluna, key=lambda w: (round(w['top']), w['x0']))
                                 if -6 <= w['top'] - ancora['top'] <= 22)
                linha = re.sub(r'\s+', ' ', re.sub(r'\d+\s?,\s?\d+|R\$|\bUND\b', '', linha.replace('\x00', ''))).strip()
                qtd = parse_qtd(linha, item['un'])
                if not qtd:
                    continue
                achados.append([item['id'], linha, preco, qtd, '', '', False])
    if not achados:
        raise MotivoErro('nenhum preço ligado a um item da lista')
    return achados, ate.isoformat()


def _ancora(palavras, tokens):
    """Primeira palavra que bate com o primeiro token, se os outros tokens estiverem perto dela."""
    for w in palavras:
        if norm(w['text']) != tokens[0]:
            continue
        ok = all(any(norm(v['text']) == t and abs(v['top'] - w['top']) <= 30 and abs(v['x0'] - w['x0']) <= 160
                     for v in palavras) for t in tokens[1:])
        if ok:
            return w
    return None
