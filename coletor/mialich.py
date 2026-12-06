"""Mialich: o jornal é PDF só de imagem. Lê a capa mais recente com OCR e guarda a validade impressa."""
import datetime as dt
import re

from .comum import MotivoErro, pedir
from .ocr import ofertas_do_texto, texto_da_imagem

PAGINA = 'https://www.mialich.com.br/ofertas?loja=4'
BASE_IMG = 'https://www.mialich.com.br/assets/uploads/jornais/'


def validade_no_texto(texto, ano):
    m = re.search(r'v[aá]lid[ao][^\n]{0,60}?(\d{1,2})\s?/\s?(\d{1,2})', texto, re.I)
    if not m:
        return None
    try:
        return dt.date(ano, int(m.group(2)), int(m.group(1)))
    except ValueError:
        return None


def coletar(itens, hoje):
    html = pedir('GET', PAGINA).text
    capas = sorted(set(re.findall(r'(capa-(\d{8})-[\w-]+\.jpg)', html)), key=lambda c: c[1], reverse=True)
    recentes = [(nome, dt.datetime.strptime(d, '%Y%m%d').date()) for nome, d in capas]
    recentes = [c for c in recentes if c[1] >= hoje - dt.timedelta(days=3)]
    if not recentes:
        raise MotivoErro('nenhuma capa de jornal dos últimos 3 dias')
    for nome, data in recentes:
        texto = texto_da_imagem(pedir('GET', BASE_IMG + nome).content)
        ate = validade_no_texto(texto, data.year)
        if not ate:
            continue
        if ate < hoje:
            raise MotivoErro(f'encarte vencido em {ate.strftime("%d/%m")}')
        ofertas = ofertas_do_texto(texto, itens, 'Mialich')
        if not ofertas:
            raise MotivoErro('OCR não casou preço com item (vai para conferir)')
        return ofertas, ate.isoformat()
    raise MotivoErro('validade não encontrada no jornal (OCR)')
