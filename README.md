# Mercado — comparador de preços, Zona Leste de Ribeirão Preto - SP

Compara 17 itens entre 5 supermercados da região e o Mercado Livre.

```
app/            o app (PWA): index.html, manifest, sw.js. Lê ../data/precos.json
coletor/        coletor Python 3.12: savegnago, atacadão (VTEX), paulistão (PDF), mialich e assaí (OCR), mercado livre (API)
data/           saída do coletor: precos.json (histórico de remessas) e status.json (motivo de cada falha)
tests/          pytest (coletor, offline) e Node/Playwright (app)
.github/workflows/coleta.yml   terça e sexta, 17h40 de Brasília, e botão manual
```

## Rodar a coleta no seu computador

```bash
pip install -r requirements.txt
sudo apt-get install -y tesseract-ocr tesseract-ocr-por   # no Windows: instalador do Tesseract com o pacote "por"
python -m coletor            # grava data/precos.json e data/status.json
python -m pytest -q          # testes offline
```

## Trocar loja ou CEP

Em `coletor/__main__.py`, ajuste as tuplas `SAVEGNAGO` e `ATACADAO`: `(site, seller, CEP)`.

## Adicionar um item

Acrescente uma entrada em `coletor/itens.json`:
- `inclui`: palavras que o nome do produto precisa ter (todas);
- `exclui`: trechos que, se aparecerem, descartam o produto;
- `un`: `rolo`, `un`, `kg` ou `L` (a quantidade é lida do nome);
- `pdf`: palavras do nome no encarte do Paulistão.

## Mercado Livre

Precisa de token da API oficial. Crie o app em developers.mercadolivre.com.br, guarde o token como segredo do GitHub `MERCADOLIVRE_TOKEN`. Sem o token, o status mostra o motivo e a lista colada à mão continua valendo.

## Regras

- Nunca inventar preço. Todo preço tem loja, fonte, data/hora e, em encarte, validade.
- Se uma loja falhar, o motivo vai para `data/status.json`; o coletor nunca apaga preço antigo.
- Uso pessoal, sem revenda. Pausa de 1,5 s entre pedidos e `robots.txt` respeitado.
