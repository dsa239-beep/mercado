"""Mercado Livre: API oficial. Precisa de token (segredo MERCADOLIVRE_TOKEN no GitHub).

Sem token, a coleta fica parada com o motivo no status; a lista colada à mão continua valendo.
A API devolve 403 sem autenticação (verificado em 06/12/2026).
"""
import os

from .comum import MotivoErro, casa, parse_qtd, pedir

ENDPOINT = 'https://api.mercadolibre.com/sites/MLB/search'


def coletar(itens):
    token = os.environ.get('MERCADOLIVRE_TOKEN')
    if not token:
        raise MotivoErro('sem token da API (segredo MERCADOLIVRE_TOKEN não configurado)')
    ofertas = []
    for item in itens:
        r = pedir('GET', ENDPOINT, params={'q': item['busca'], 'limit': 30},
                  headers={'Authorization': f'Bearer {token}'})
        for res in r.json().get('results', []):
            titulo = res.get('title', '')
            if not casa(titulo, item):
                continue
            qtd = parse_qtd(titulo, item['un'])
            preco = res.get('price')
            if qtd and preco and preco > 0:
                ofertas.append([item['id'], titulo, float(preco), qtd, res.get('permalink', ''), '', False])
                break
    if not ofertas:
        raise MotivoErro('a API não devolveu nenhum item casado')
    return ofertas
