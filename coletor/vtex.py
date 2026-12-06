"""Lojas VTEX (Savegnago e Atacadão): busca o produto e simula o preço do seller da loja."""
from .comum import MotivoErro, casa, parse_qtd, pedir


def preco_da_loja(base, seller, cep, sku):
    """Preço do seller para o SKU, só se estiver disponível. Valor do VTEX vem em centavos."""
    r = pedir('POST', f'{base}/api/checkout/pub/orderForms/simulation',
              params={'RnbBehavior': 0, 'sc': 1},
              json={'items': [{'id': str(sku), 'quantity': 1, 'seller': seller}], 'country': 'BRA', 'postalCode': cep})
    for it in r.json().get('items', []):
        if (str(it.get('id')) == str(sku) and it.get('seller') == seller
                and it.get('availability') == 'available' and it.get('price', 0) > 0):
            return it['price'] / 100
    return None


def coletar(base, seller, cep, itens):
    """Devolve (ofertas, contagem). Ofertas: [item, desc, preco, qtd, url, cupom, sem]."""
    ofertas, sem_preco = [], []
    for item in itens:
        r = pedir('GET', f'{base}/api/catalog_system/pub/products/search',
                  params={'ft': item['busca'], '_from': 0, '_to': 19})
        achou = False
        for p in r.json():
            if not casa(p.get('productName', ''), item):
                continue
            qtd = parse_qtd(p['productName'], item['un'])
            if not qtd:
                continue
            for it in p.get('items', [])[:3]:
                preco = preco_da_loja(base, seller, cep, it['itemId'])
                if preco:
                    ofertas.append([item['id'], p['productName'], preco, qtd, f"{base}/{p['linkText']}/p", '', False])
                    achou = True
                    break
            if achou:
                break
        if not achou:
            sem_preco.append(item['id'])
    if not ofertas:
        raise MotivoErro(f'nenhum item com preço do vendedor {seller} (CEP {cep})')
    return ofertas
