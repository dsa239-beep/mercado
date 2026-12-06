"""Testes offline do coletor (fixtures salvas em 06/12/2026). Rode: python -m pytest -q"""
import datetime as dt
from pathlib import Path

import pytest

from coletor import paulistao
from coletor.comum import ITENS, MotivoErro, casa, parse_qtd, validar, remessa
from coletor.ocr import ofertas_do_texto
from coletor.mialich import validade_no_texto
from coletor.assai import drupal_settings

FIX = Path(__file__).parent / 'fixtures'
ITEM = {i['id']: i for i in ITENS}


def test_quantidade_como_no_app():
    assert parse_qtd('Arroz 5kg', 'kg') == 5
    assert parse_qtd('Tixan 700g', 'kg') == 0.7
    assert parse_qtd('Papel 12 rolos', 'rolo') == 12
    assert parse_qtd('Detergente Kit c/ 6 un', 'un') == 6
    assert parse_qtd('Água 1L', 'L') == 1
    assert parse_qtd('Água 500ml', 'L') == 0.5
    assert parse_qtd('Trident 8g', 'un') == 1


def test_casa_exige_palavras_e_recusa_exclusoes():
    assert casa('Arroz Branco Tipo 1 5kg', ITEM['arroz'])
    assert not casa('Arroz Integral 5kg', ITEM['arroz'])
    assert not casa('Arroz Branco 1kg', ITEM['arroz'])  # 5kg obrigatório
    assert casa('Azeite O-live Extra Virgem 450ml', ITEM['azeite'])
    assert not casa('Azeite Oliveira da Serra 500ml', ITEM['azeite'])


def test_paulistao_liga_preco_ao_produto_certo():
    pdf = (FIX / 'paulistao_2026-12-04.pdf').read_bytes()
    dia = dt.date(2026, 12, 4)  # mesmo dia da validade impressa
    ofertas, ate = paulistao.coletar(ITENS, dia, pdf_bytes=pdf)
    assert ate == '2026-12-04'
    por_item = {o[0]: o for o in ofertas}
    assert por_item['arroz'][2] == pytest.approx(19.90)
    assert por_item['arroz'][3] == 5
    assert por_item['tixan'][2] == pytest.approx(5.99)
    assert por_item['tixan'][3] == pytest.approx(0.7)
    assert por_item['papel-toalha'][2] == pytest.approx(2.29)
    assert '19' not in por_item['arroz'][1] and 'Açúcar' not in por_item['arroz'][1]


def test_paulistao_recusa_encarte_vencido():
    pdf = (FIX / 'paulistao_2026-12-04.pdf').read_bytes()
    with pytest.raises(MotivoErro, match='vencido em 04/12'):
        paulistao.coletar(ITENS, dt.date(2026, 12, 6), pdf_bytes=pdf)


def test_ocr_so_aceita_r_reais_que_casam_com_item():
    texto = "ARROZ CAMIL TIPO 1 5KG R$ 19,90\nFEIJAO CARIOCA 1KG 8,50\nTIXAN YPE SACHE 800G R$ 9,99\nLEITE SEM PRECO R$ 12,00"
    ofertas = ofertas_do_texto(texto, ITENS, 'Mialich')
    ids = {o[0] for o in ofertas}
    assert 'arroz' in ids and 'tixan' in ids
    assert 'feijao' not in ids  # sem R$: não entra
    assert 'leite-po' not in ids  # R$ mas sem item casando


def test_validade_do_jornal_no_ocr():
    assert validade_no_texto('Ofertas válidas até 09/12 enquanto durarem', 2026).isoformat() == '2026-12-09'
    assert validade_no_texto('sem data nenhuma', 2026) is None


def test_assai_sem_ofertas_json_para_com_motivo():
    assert drupal_settings('<script>Drupal.settings, {"assai":{"lojas":[]}});</script>') == {'assai': {'lojas': []}}


def test_validar_descarta_oferta_ruim_sem_parar_a_remessa():
    r = remessa('Savegnago', [
        ['arroz', 'Arroz 5kg', 17.5, 5, '', '', False],
        ['arroz', 'Arroz preço zero', 0, 5, '', '', False],
        ['item-inexistente', 'x', 3, 1, '', '', False],
        ['feijao', 'sem quantidade', 6.9, 0, '', '', False],
    ], 'teste', dt.datetime(2026, 12, 6, 15, 30))
    r = validar(r)
    assert [o[0] for o in r['ofertas']] == ['arroz']


def test_encarte_sem_validade_nao_passa():
    r = remessa('Mialich', [['arroz', 'Arroz', 20, 5, '', '', False]], 'teste', dt.datetime(2026, 12, 6, 15, 30))
    with pytest.raises(MotivoErro):
        validar(r)
