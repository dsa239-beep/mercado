// Testes do Mercado.html (Fases 1, 2, 3 e 4 do PLANO_MERCADO_CODE.md)
// uso: node tests/app.test.js [caminho/para/Mercado.html]
const { chromium } = require('playwright');
const fs = require('fs');
const os = require('os');
const path = require('path');
const http = require('http');
const assert = require('assert');

const HTML = path.resolve(process.argv[2] || path.join(__dirname, '..', 'Mercado.html'));
const LOJAS = ['Savegnago', 'Atacadão', 'Mialich', 'Paulistão Atacadista', 'Assaí'];
const REF_IDS = ['ml-2026-12-05-1335', 'sav-2026-12-05-1355', 'sav-2026-12-06-lj62', 'ata-2026-12-06-626',
  'mia-2026-12-06-enc', 'pau-2026-12-04-jor', 'ass-2026-12-06-240'];

const ymd = d => d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
const diaDeHoje = off => { const d = new Date(); d.setDate(d.getDate() + off); return ymd(d); };
const norm = s => String(s).replace(/\s+/g, ' ').trim();

const ITEM = (id, nome, un = 'un') => ({ id, nome, det: '', un, per: false, qtd: null, alvo: null });
const OF = (id, item, canal, preco, qtd, quando = '2026-12-06T11:30') =>
  ({ id, item, canal, desc: id, preco, qtd, url: '', frete: null, cupom: '', cupomOk: false, cond: 'normal', sem: false, quando, semHora: false, fonte: 'teste' });
const ESTADO = (itens, ofertas) => ({
  v: 1, lojas: LOJAS.slice(), itens,
  cfg: { pct: 40, queda: 5, dias: 3, difMin: 2, cupom: { cod: '', pct: 0, val: 0, min: 0, ok: false }, orc: '', loja: '' },
  comprados: {}, refs: REF_IDS.slice(), ofertas
});

// 3 itens com preços dos dois lados: total conferido à mão (ver abaixo)
const SEED_TOTAL = ESTADO(
  [ITEM('detergente', 'Detergente'), ITEM('arroz', 'Arroz', 'kg'), ITEM('feijao', 'Feijão', 'kg')],
  [OF('a1', 'detergente', 'Savegnago', 2.29, 1), OF('a2', 'detergente', 'Atacadão', 2.79, 1), OF('a3', 'detergente', 'ML', 25.50, 6, '2026-12-05T13:35'),
   OF('a4', 'arroz', 'Savegnago', 17.50, 5), OF('a5', 'arroz', 'ML', 42.88, 5, '2026-12-05T13:35'),
   OF('a6', 'feijao', 'Savegnago', 6.95, 1), OF('a7', 'feijao', 'ML', 10.32, 1, '2026-12-05T13:35')]
);
// conta manual: supermercados 2,29×6 + 17,50 + 6,95 = 38,19 · Mercado Livre 25,50 + 42,88 + 10,32 = 78,70
// diferença 40,51 a favor de Supermercados

// casos visuais: detergente (sup ganha), trident (ML ganha), azeite (empate), leite em pó (só um lado)
const SEED_VISUAL = ESTADO(
  [ITEM('detergente', 'Detergente'), ITEM('trident', 'Trident'), ITEM('azeite', 'Azeite'), ITEM('leite-po', 'Leite em pó')],
  [OF('v1', 'detergente', 'Savegnago', 2.29, 1), OF('v2', 'detergente', 'ML', 25.50, 6, '2026-12-05T13:35'),
   OF('v3', 'trident', 'Savegnago', 3.85, 1), OF('v4', 'trident', 'ML', 8.99, 4, '2026-12-05T13:35'),
   OF('v5', 'azeite', 'Atacadão', 27.90, 1), OF('v6', 'azeite', 'ML', 27.90, 1, '2026-12-05T13:35'),
   OF('v7', 'leite-po', 'Savegnago', 17.40, 1)]
);

(async () => {
  const resultados = [];
  const teste = async (nome, fn) => {
    try { await fn(); resultados.push(['OK   ', nome]); }
    catch (e) { resultados.push(['FALHA', nome, e.message.split('\n')[0]]); }
  };
  const browser = await chromium.launch();
  const paginas = [];
  const abrir = async (url, { state = null, width = 1280, height = 900, scheme = 'light' } = {}) => {
    const ctx = await browser.newContext({ viewport: { width, height }, colorScheme: scheme });
    const page = await ctx.newPage();
    const erros = [];
    page.on('pageerror', e => erros.push('erro de página: ' + e.message));
    page.on('console', m => { if (m.type() === 'error' && !/Failed to load resource|ERR_|fonts\.g/.test(m.text())) erros.push('console: ' + m.text()); });
    if (state) await page.addInitScript(s => localStorage.setItem('mercado-v1', s), JSON.stringify(state));
    await page.goto(url);
    await page.waitForTimeout(300);
    paginas.push({ page, ctx, erros });
    return page;
  };
  const fileUrl = hash => 'file://' + HTML + (hash || '');

  // ---------- Fase 4: lógica pura ----------
  await teste('lógica: unit, frete só no Mercado Livre', async () => {
    const page = await abrir(fileUrl());
    const r = await page.evaluate(() => {
      const L = window.MercadoLogica;
      return { semFrete: L.unit({ preco: 10, qtd: 5, canal: 'Savegnago' }), comFrete: L.unit({ preco: 10, qtd: 5, canal: 'ML', frete: 4 }),
        freteNaoML: L.unit({ preco: 10, qtd: 5, canal: 'Savegnago', frete: 4 }) };
    });
    assert.strictEqual(r.semFrete, 2); assert.strictEqual(r.comFrete, 2.8); assert.strictEqual(r.freteNaoML, 2);
  });
  await teste('lógica: parseQtd (kg, g, rolos, kit, L, ml)', async () => {
    const page = await abrir(fileUrl());
    const r = await page.evaluate(() => { const q = window.MercadoLogica.parseQtd; return [
      q('Arroz 5kg', 'kg'), q('Arroz 500 g', 'kg'), q('Papel 12 rolos', 'rolo'), q('Detergente Kit c/ 6 un', 'un'), q('Água 1L', 'L'), q('Água 500ml', 'L')]; });
    assert.deepStrictEqual(r, [5, 0.5, 12, 6, 1, 0.5]);
  });
  await teste('lógica: custo x benefício respeita o limite de %', async () => {
    const page = await abrir(fileUrl());
    const r = await page.evaluate(() => {
      const L = window.MercadoLogica;
      const lista = [{ canal: 'Savegnago', preco: 5, qtd: 1, sem: false }, { canal: 'Savegnago', preco: 33, qtd: 6, sem: false }];
      return { com40: L.custoBen(lista, 40).o.qtd, com5: L.custoBen(lista, 5) };
    });
    assert.strictEqual(r.com40, 6); assert.strictEqual(r.com5, null);
  });
  await teste('lógica: vencimento de encarte (sai da comparação no dia seguinte)', async () => {
    const page = await abrir(fileUrl());
    const r = await page.evaluate(() => {
      const L = window.MercadoLogica;
      const d = n => { const x = new Date(); x.setDate(x.getDate() + n); return x.getFullYear() + '-' + String(x.getMonth() + 1).padStart(2, '0') + '-' + String(x.getDate()).padStart(2, '0'); };
      return { ontem: L.vencida({ ate: d(-1) }), hoje: L.vencida({ ate: d(0) }), amanha: L.vencida({ ate: d(1) }),
        validaOntem: L.valida({ preco: 5, qtd: 1, ate: d(-1) }), validaHoje: L.valida({ preco: 5, qtd: 1, ate: d(0) }) };
    });
    assert.strictEqual(r.ontem, true); assert.strictEqual(r.hoje, false); assert.strictEqual(r.amanha, false);
    assert.strictEqual(r.validaOntem, false); assert.strictEqual(r.validaHoje, true);
  });
  await teste('lógica: parseLinha reconhece item, preço, quantidade e link', async () => {
    const page = await abrir(fileUrl());
    const r = await page.evaluate(() => window.MercadoLogica.parseLinha(
      '1. Papel toalha: Snob Kit 6 rolos — R$ 28,36 | https://www.mercadolivre.com.br/x/p/MLB1',
      [{ id: 'papel-toalha', nome: 'Papel toalha', un: 'rolo' }], 'ML'));
    assert.strictEqual(r.item, 'papel-toalha'); assert.strictEqual(r.preco, 28.36); assert.strictEqual(r.qtd, 6);
    assert.ok(r.url.startsWith('https://'));
  });

  // ---------- Fase 1: total do carrinho ----------
  await teste('total: soma manual de 3 itens bate com a tela (38,19 × 78,70)', async () => {
    const page = await abrir(fileUrl('#lista'), { state: SEED_TOTAL });
    const r = await page.evaluate(() => ({
      titulo: document.querySelector('#t-cesta').textContent,
      sup: document.querySelector('#cesta .etq:nth-child(1) .big').textContent,
      ml: document.querySelector('#cesta .etq:nth-child(2) .big').textContent,
      nota: document.querySelector('#cestaNota').textContent,
    }));
    assert.strictEqual(r.titulo, 'Total do carrinho');
    assert.strictEqual(norm(r.sup).replace(/\s/g, ''), 'R$38,19');
    assert.strictEqual(norm(r.ml).replace(/\s/g, ''), 'R$78,70');
    assert.strictEqual(norm(r.nota), '3 de 3 itens com preço nos dois lados · diferença R$ 40,51 a favor de Supermercados');
  });
  await teste('total: aparece depois do último item da lista', async () => {
    const page = await abrir(fileUrl('#lista'), { state: SEED_TOTAL });
    const r = await page.evaluate(() => {
      const cards = [...document.querySelectorAll('#listaWrap .card')];
      const ultimo = cards[cards.length - 1].getBoundingClientRect();
      const tot = document.querySelector('#totalCarrinho').getBoundingClientRect();
      return { acima: tot.top >= ultimo.bottom - 1, cards: cards.length };
    });
    assert.ok(r.cards >= 3); assert.ok(r.acima, 'total não está abaixo da lista');
  });
  await teste('total: sem rolagem lateral e sem estouro dos números em 320, 390 e 1280 px', async () => {
    for (const width of [320, 390, 1280]) {
      const page = await abrir(fileUrl('#lista'), { state: SEED_TOTAL, width });
      const r = await page.evaluate(() => ({
        rolagem: document.documentElement.scrollWidth - window.innerWidth,
        estouro: [...document.querySelectorAll('#cesta .big')].map(b => b.scrollWidth - b.clientWidth),
      }));
      assert.ok(r.rolagem <= 0, `rolagem lateral de ${r.rolagem}px em ${width}px`);
      assert.ok(r.estouro.every(v => v <= 0), `número estourado em ${width}px: ${r.estouro}`);
    }
  });

  // ---------- Fase 2: blocos vencedores ----------
  const vencedores = async scheme => {
    const page = await abrir(fileUrl('#lista'), { state: SEED_VISUAL, scheme });
    return page.evaluate(() => {
      const lum = c => { const v = c.match(/[\d.]+/g).slice(0, 3).map(n => { n /= 255; return n <= 0.03928 ? n / 12.92 : Math.pow((n + 0.055) / 1.055, 2.4); });
        return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]; };
      const razao = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };
      const fundo = el => { for (let e = el; e; e = e.parentElement) { const c = getComputedStyle(e).backgroundColor; const m = c.match(/[\d.]+/g);
        if (m && (m.length < 4 || Number(m[3]) > 0)) return c; } return null; };
      const textos = [];
      document.querySelectorAll('.win').forEach(w => {
        [w, ...w.querySelectorAll('*')].forEach(el => {
          if (![...el.childNodes].some(n => n.nodeType === 3 && n.textContent.trim())) return;
          const cor = getComputedStyle(el).color, bg = fundo(el);
          textos.push({ txt: el.textContent.trim().slice(0, 30), cor, fundo: bg, razao: bg ? razao(cor, bg) : 0 });
        });
      });
      const cartoes = [...document.querySelectorAll('article.card')].map(a => ({
        item: a.querySelector('h3').textContent,
        win: [...a.querySelectorAll('.lado.win h4')].map(h => h.textContent),
      }));
      return { textos, cartoes };
    });
  };
  await teste('vencedor: texto branco com contraste ≥ 4,5:1 no tema claro', async () => {
    const r = await vencedores('light');
    assert.ok(r.textos.length > 0, 'nenhum bloco vencedor');
    const ruins = r.textos.filter(t => t.razao < 4.5 || t.cor !== 'rgb(255, 255, 255)');
    assert.strictEqual(ruins.length, 0, JSON.stringify(ruins.slice(0, 3)));
  });
  await teste('vencedor: texto branco com contraste ≥ 4,5:1 no tema escuro', async () => {
    const r = await vencedores('dark');
    assert.ok(r.textos.length > 0, 'nenhum bloco vencedor');
    const ruins = r.textos.filter(t => t.razao < 4.5 || t.cor !== 'rgb(255, 255, 255)');
    assert.strictEqual(ruins.length, 0, JSON.stringify(ruins.slice(0, 3)));
  });
  await teste('vencedor: só um lado por item; empate e item com um lado só ficam sem verde', async () => {
    const r = await vencedores('light');
    const por = nome => r.cartoes.find(c => c.item.startsWith(nome));
    assert.deepStrictEqual(por('Detergente').win, ['Supermercados']);
    assert.deepStrictEqual(por('Trident').win, ['Mercado Livre']);
    assert.deepStrictEqual(por('Azeite').win, [], 'empate não deve ter vencedor');
    assert.deepStrictEqual(por('Leite').win, [], 'item sem os dois lados não deve ter vencedor');
  });

  // ---------- Fase 3: app sem Claude e coleta publicada ----------
  await teste('app: sem dependência do Claude (sem botão de IA nem acesso ao banco remoto)', async () => {
    const html = fs.readFileSync(HTML, 'utf8');
    for (const trecho of ['window.claude', 'btnLerIA', 'Ler com IA', 'conectar()', 'ligarIA']) assert.ok(!html.includes(trecho), 'ainda existe: ' + trecho);
  });
  await teste('app: botão de coleta aparece só quando COLETA_URL está configurado', async () => {
    const configurado = /const COLETA_URL='[^']+'/.test(fs.readFileSync(HTML, 'utf8'));
    const page = await abrir(fileUrl('#lista'));
    const r = await page.evaluate(() => ({ oculto: document.querySelector('#btnAtColeta').classList.contains('hide'), aviso: document.querySelector('#atSemUrl').hidden }));
    assert.strictEqual(r.oculto, !configurado);
    assert.strictEqual(r.aviso, configurado);
  });
  await teste('coleta publicada: lê precos.json, aplica encarte válido, ignora encarte vencido e mostra falha da loja', async () => {
    const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'mercado-site-'));
    fs.copyFileSync(HTML, path.join(dir, 'index.html'));
    for (const extra of ['sw.js', 'manifest.webmanifest', 'icone.svg']) {
      const origem = path.join(path.dirname(HTML), extra);
      if (fs.existsSync(origem)) fs.copyFileSync(origem, path.join(dir, extra));
    }
    fs.mkdirSync(path.join(dir, 'data'));
    fs.writeFileSync(path.join(dir, 'data', 'precos.json'), JSON.stringify([
      { id: 'ass-teste-hoje', canal: 'Assaí', quando: diaDeHoje(0) + 'T09:00', fonte: 'teste', ate: diaDeHoje(0),
        ofertas: [['sal', 'Sal teste', 2.10, 1, '', '', false]] },
      { id: 'mia-teste-vencido', canal: 'Mialich', quando: diaDeHoje(-2) + 'T09:00', fonte: 'teste', ate: diaDeHoje(-1),
        ofertas: [['feijao', 'Feijão encarte vencido', 0.5, 1, '', '', false]] }]));
    fs.writeFileSync(path.join(dir, 'data', 'status.json'), JSON.stringify({ lojas: { 'Assaí': { ok: false, motivo: 'site fora do ar' }, 'Savegnago': { ok: true } } }));
    const server = http.createServer((req, res) => {
      const f = path.join(dir, decodeURIComponent(new URL(req.url, 'http://x').pathname));
      fs.readFile(f, (e, b) => { if (e) { res.writeHead(404); res.end(); return; }
        const tipos = { '.json': 'application/json', '.js': 'text/javascript', '.webmanifest': 'application/manifest+json', '.svg': 'image/svg+xml' };
        res.writeHead(200, { 'Content-Type': tipos[path.extname(f)] || 'text/html; charset=utf-8' }); res.end(b); });
    });
    await new Promise(ok => server.listen(0, '127.0.0.1', ok));
    try {
      const page = await abrir(`http://127.0.0.1:${server.address().port}/index.html#lista`);
      await page.waitForFunction(() => document.querySelector('#status').textContent.includes('Assaí'), null, { timeout: 5000 });
      const r = await page.evaluate(() => {
        const card = [...document.querySelectorAll('article.card')].find(a => a.querySelector('h3').textContent.startsWith('Sal'));
        const sup = card.querySelector('.lado .p').textContent;
        const feijao = [...document.querySelectorAll('article.card')].find(a => a.querySelector('h3').textContent.startsWith('Feijão'));
        return { status: document.querySelector('#status').textContent, sup, encerrado: feijao.textContent.includes('oferta encerrada em'),
          supFeijao: feijao.querySelector('.lado .p').textContent };
      });
      assert.ok(r.status.includes('Preços atualizados'), r.status);
      assert.ok(r.status.includes('Assaí: sem coleta hoje (site fora do ar)'), r.status);
      assert.ok(r.sup.includes('2,10'), 'preço do encarte válido não entrou: ' + r.sup);
      assert.ok(r.encerrado, 'encarte vencido não foi marcado como encerrado');
      assert.ok(!r.supFeijao.includes('0,50'), 'encarte vencido entrou na comparação: ' + r.supFeijao);
    } finally { server.close(); }
  });

  // ---------- Fase 4: layout e acessibilidade ----------
  await teste('layout: sem rolagem lateral e alvos de toque ≥ 24 px em 320 e 390 px', async () => {
    for (const hash of ['#lista', '#mercado', '#ajustes']) for (const width of [320, 390]) {
      const page = await abrir(fileUrl(hash), { state: SEED_VISUAL, width });
      const r = await page.evaluate(() => ({
        rolagem: document.documentElement.scrollWidth - window.innerWidth,
        pequenos: [...document.querySelectorAll('button,a,input,select,textarea')]
          .filter(el => el.offsetParent !== null).map(el => { const b = el.getBoundingClientRect();
            return { id: el.id || el.tagName, w: Math.round(b.width), h: Math.round(b.height) }; })
          .filter(x => x.w > 0 && (x.w < 24 || x.h < 24)),
      }));
      assert.ok(r.rolagem <= 0, `rolagem lateral em ${hash} ${width}px: ${r.rolagem}`);
      assert.strictEqual(r.pequenos.length, 0, `alvos pequenos em ${hash} ${width}px: ${JSON.stringify(r.pequenos.slice(0, 4))}`);
    }
  });
  await teste('erros: nenhum erro de página ou de console nas telas principais', async () => {
    for (const hash of ['#lista', '#pereciveis', '#mercado', '#ajustes']) await abrir(fileUrl(hash), { state: SEED_VISUAL });
    const erros = paginas.flatMap(p => p.erros);
    assert.strictEqual(erros.length, 0, erros.slice(0, 3).join(' | '));
  });

  for (const p of paginas) { await p.ctx.close(); }
  await browser.close();

  let falhas = 0;
  for (const r of resultados) { console.log(r.join('  ')); if (r[0] === 'FALHA') falhas++; }
  console.log(`\n${resultados.length - falhas} de ${resultados.length} testes passaram`);
  process.exit(falhas ? 1 : 0);
})().catch(e => { console.error(e); process.exit(2); });
