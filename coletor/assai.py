"""Assaí, loja Imigrantes (loja_id 240): encartes do Drupal, com OCR nas imagens das páginas.

Hoje a página da loja não traz `assai.ofertasJson` (verificado em 06/12/2026): o coletor
para com o motivo, em vez de chutar. O caminho completo fica pronto para quando o JSON voltar.
"""
import datetime as dt
import json

from .comum import MotivoErro, pedir
from .ocr import ofertas_do_texto, texto_da_imagem

PAGINA = 'https://www.assai.com.br/ofertas/sao-paulo/assai-ribeirao-preto-imigrantes'
LOJA_ID = '240'


def drupal_settings(html):
    i = html.find('Drupal.settings, ')
    if i < 0:
        return None
    try:
        obj, _ = json.JSONDecoder().raw_decode(html[i + len('Drupal.settings, '):])
        return obj
    except ValueError:
        return None


def coletar(itens, hoje):
    html = pedir('GET', PAGINA).text
    oj = ((drupal_settings(html) or {}).get('assai') or {}).get('ofertasJson')
    if not oj:
        raise MotivoErro('encarte não encontrado na página da loja (ofertasJson ausente)')
    if isinstance(oj, str):
        oj = json.loads(oj)
    lista = oj if isinstance(oj, list) else list(oj.values())
    vigentes = [e for e in lista
                if LOJA_ID in [str(x) for x in (e.get('lojas') or [])]
                and str(e.get('start_date', '9999'))[:10] <= hoje.isoformat() <= str(e.get('end_date', '0000'))[:10]]
    if not vigentes:
        raise MotivoErro('nenhum encarte vigente para a loja Imigrantes (240)')
    ate = max(str(e['end_date'])[:10] for e in vigentes)
    ofertas = []
    for e in vigentes:
        for img in e.get('images') or []:
            ofertas += ofertas_do_texto(texto_da_imagem(pedir('GET', img['url']).content), itens, 'Assaí')
    if not ofertas:
        raise MotivoErro('OCR não casou preço com item (vai para conferir)')
    return ofertas, ate
