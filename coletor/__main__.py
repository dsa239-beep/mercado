"""Roda a coleta das 6 fontes: `python -m coletor`.

Cada loja roda isolada: se uma falhar, as outras seguem e o motivo vai para data/status.json.
"""
import datetime as dt
import sys
import traceback

from . import assai, mercadolivre, mialich, paulistao, vtex
from .comum import DATA, ITENS, MotivoErro, gravar, remessa, validar

SAVEGNAGO = ('https://www.savegnago.com.br', 'savegnagoioribeiraopreto62', '14096350')
ATACADAO = ('https://www.atacadao.com.br', 'atacadaobr626', '14094140')


def main():
    agora = dt.datetime.now().replace(second=0, microsecond=0)
    hoje = agora.date()
    remessas, status = [], {}

    fontes = [
        ('Savegnago', 'site Savegnago, loja 62 (VTEX)', lambda: (vtex.coletar(*SAVEGNAGO, ITENS), None)),
        ('Atacadão', 'site Atacadão, Av. Henri Nestlé (VTEX)', lambda: (vtex.coletar(*ATACADAO, ITENS), None)),
        ('Mialich', 'jornal Mialich (OCR da capa)', lambda: mialich.coletar(ITENS, hoje)),
        ('Paulistão Atacadista', 'jornal Paulistão Ribeirão Preto (PDF)', lambda: paulistao.coletar(ITENS, hoje)),
        ('Assaí', 'encarte Assaí Imigrantes (site)', lambda: assai.coletar(ITENS, hoje)),
        ('ML', 'Mercado Livre (API)', lambda: (mercadolivre.coletar(ITENS), None)),
    ]
    nomes = {'ML': 'Mercado Livre'}

    for chave, fonte, fn in fontes:
        nome = nomes.get(chave, chave)
        try:
            ofertas, ate = fn()
            r = validar(remessa(chave, ofertas, fonte, agora, ate))
            remessas.append(r)
            if r['ofertas']:
                status[nome] = {'ok': True, 'itens': len(r['ofertas'])}
            else:
                status[nome] = {'ok': False, 'motivo': 'nenhum preço válido depois da conferência'}
        except MotivoErro as e:
            status[nome] = {'ok': False, 'motivo': str(e)}
        except Exception as e:  # uma loja nunca derruba as outras
            status[nome] = {'ok': False, 'motivo': f'erro inesperado ({type(e).__name__})'}
            traceback.print_exc(file=sys.stderr)
        print(f"{nome}: {status[nome]}")

    status_geral = {'quando': agora.strftime('%Y-%m-%dT%H:%M'), 'lojas': status}
    novas = gravar(remessas, status_geral)
    print(f'{len(novas)} remessa(s) nova(s) gravada(s) em data/precos.json')
    return 0


if __name__ == '__main__':
    sys.exit(main())
