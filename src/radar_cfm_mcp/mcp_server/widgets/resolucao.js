/* Peças comuns dos cartões do CFM: a situação da norma e o cartão de uma resolução.
 * A situação sai na ordem revogada, suspensa, vigente: "Vigente" nunca aparece com suspensão marcada. */
var FRASE_FONTE = 'Confira sempre o texto oficial no portal do CFM antes de tratar qualquer trecho como a posição do CFM.';
var LIMITE_CARTOES = 30;
var raiz = document.getElementById('raiz');

function situacao(r) {
  if (r.vigente === false) return { texto: 'Revogada', classe: 'ruim' };
  if (r.suspensa) return { texto: r.suspensao_parcial ? 'Suspensa em parte' : 'Suspensa', classe: r.suspensao_parcial ? 'aviso' : 'ruim' };
  if (r.suspensao_parcial) return { texto: 'Suspensa em parte', classe: 'aviso' };
  return { texto: 'Vigente', classe: 'ok' };
}

function dobra(titulo, textos, aberta) {
  var d = el('details', 'artigo');
  d.dataset.testid = 'artigo';
  d.open = !!aberta;
  d.append(el('summary', '', titulo));
  textos.forEach(function (t) { d.append(el('div', 'texto', t)); });
  return d;
}
/** Os artigos que a consulta escolheu. O Claude corta cartão alto: na primeira norma vai uma dobra por artigo,
 * com o primeiro aberto; nas outras, uma dobra só com todos. */
function artigosDaNorma(artigos, primeira) {
  if (!primeira) return [dobra(artigos.length === 1 ? '1 artigo sobre o que você perguntou' : artigos.length + ' artigos sobre o que você perguntou', artigos, false)];
  return artigos.map(function (texto, i) {
    var m = /^(Art\.?\s*\d+(?:\.\d+)*\s*[ºo°]?(?:-[A-Z])?)[\s.:-]*/i.exec(texto);
    return dobra(m ? m[1] : 'Artigo', [m ? texto.slice(m[0].length) : texto], i === 0);
  });
}

function pedidoDeResumo(r) {
  if (!/^\d{1,5}\/\d{4}$/.test(r.identificador || '')) return '';
  return 'Resuma a Resolução CFM nº ' + r.identificador + ': o que ela determina, a quem se aplica e se está vigente, citando os artigos e o link do texto oficial.';
}

function cartaoResolucao(r, compacto, primeira) {
  var s = situacao(r);
  var c = el('article', 'item');
  c.dataset.testid = 'resolucao';
  var l1 = el('div', 'linha1');
  var selo = el('span', 'selo ' + s.classe, s.texto);
  selo.dataset.testid = 'situacao';
  l1.append(el('div', 'nome', 'Resolução CFM nº ' + r.identificador), selo);
  c.append(l1);
  var campos = el('div', 'campos');
  // Número e ano já estão no título.
  campos.append(campo('Publicada em', r.data_publicacao ? dataBR(r.data_publicacao) : 'data não extraída'));
  c.append(campos);
  if (r.ementa) c.append(el('div', 'texto', r.ementa));
  if (r.nota_vigencia) c.append(el('span', 'chip aviso', 'Marcação no portal: ' + r.nota_vigencia));
  if (r.revogada_por) {
    var rev = 'Revogada por ' + r.revogada_por;
    if (r.revogada_por_confere === false) {
      rev += ': esse número não existe na base, o portal do CFM erra o ano nesses casos.';
      if (r.revogada_por_provavel) rev += ' Provável: ' + r.revogada_por_provavel + ' (inferência nossa, confirme na fonte).';
    }
    c.append(el('div', 'texto fraco', rev));
  }
  if (!compacto) {
    var artigos = r.artigos || [];
    if (artigos.length) artigosDaNorma(artigos, primeira).forEach(function (n) { c.append(n); });
    else if (r.trecho_relevante) c.append(el('div', 'texto fraco trecho', 'Trecho: ' + r.trecho_relevante));
    else if (r.texto_completo_disponivel === false) c.append(el('span', 'chip', 'O texto integral não foi baixado: a busca viu só a ementa. Abra a fonte antes de afirmar o que a norma diz.'));
    else c.append(el('span', 'chip', 'O termo não aparece no texto, mas isso não prova que a norma não trate do assunto.'));
  }
  if (r.metadados_incompletos) c.append(el('span', 'chip aviso', 'Metadados incompletos no portal'));
  var ligacoes = el('div', 'texto');
  [link(r.url_origem, 'Texto oficial no portal do CFM'), link(r.url_pdf, 'PDF')].forEach(function (a) { if (a) ligacoes.append(a); });
  if (ligacoes.firstChild) c.append(ligacoes);
  var pedido = resumir(pedidoDeResumo(r));
  if (pedido) c.append(pedido);
  return c;
}
