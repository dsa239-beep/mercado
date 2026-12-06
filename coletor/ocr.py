"""OCR (Tesseract, português) para encartes em imagem. Só aceita preço no padrão R$ 0,00 que case com um item."""
import re
import subprocess
import tempfile
from pathlib import Path

from .comum import casa, parse_qtd


def texto_da_imagem(img_bytes):
    with tempfile.TemporaryDirectory() as d:
        caminho = Path(d) / 'pagina.jpg'
        caminho.write_bytes(img_bytes)
        r = subprocess.run(['tesseract', str(caminho), 'stdout', '-l', 'por', '--psm', '6'],
                           capture_output=True, text=True, timeout=120)
        return r.stdout


def ofertas_do_texto(texto, itens, canal_fonte):
    """Linhas com 'R$ 0,00' que casam com um item. Devolve lista [item, desc, preco, qtd, url, cupom, sem]."""
    achados = {}
    for linha in texto.splitlines():
        m = re.search(r'R\$\s?(\d{1,3}(?:\.\d{3})*,\d{2})', linha)
        if not m:
            continue
        preco = float(m.group(1).replace('.', '').replace(',', '.'))
        desc = re.sub(r'\s+', ' ', re.sub(r'R\$\s?\S+', '', linha)).strip(' -–|')
        for item in itens:
            if casa(desc, item):
                qtd = parse_qtd(desc, item['un'])
                if qtd and item['id'] not in achados:
                    achados[item['id']] = [item['id'], desc, preco, qtd, '', '', False]
                break
    return list(achados.values())

