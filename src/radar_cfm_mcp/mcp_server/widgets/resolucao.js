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

function cartaoResolucao(r, compacto) {
  var s = situacao(r);
  var c = el('article', 'item');
  c.dataset.testid = 'resolucao';
  var l1 = el('div', 'linha1');
  var selo = el('span', 'selo ' + s.classe, s.texto);
  selo.dataset.testid = 'situacao';
  l1.append(el('div', 'nome', 'Resolução CFM nº ' + r.identificador), selo);
  c.append(l1);
  var campos = el('div', 'campos');
  // Na lista, número e ano já estão no título.
  [compacto ? null : campo('Número', r.numero), compacto ? null : campo('Ano', r.ano),
   campo('Publicada em', r.data_publicacao ? dataBR(r.data_publicacao) : 'data não extraída')].forEach(function (n) { if (n) campos.append(n); });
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
    if (r.trecho_relevante) c.append(el('div', 'texto fraco', 'Trecho: ' + r.trecho_relevante));
    else if (r.texto_completo_disponivel === false) c.append(el('span', 'chip', 'O texto integral não foi baixado: a busca viu só a ementa. Abra a fonte antes de afirmar o que a norma diz.'));
    else c.append(el('span', 'chip', 'O termo não aparece no texto, mas isso não prova que a norma não trate do assunto.'));
  }
  if (r.metadados_incompletos) c.append(el('span', 'chip aviso', 'Metadados incompletos no portal'));
  var ligacoes = el('div', 'texto');
  [link(r.url_origem, 'Texto oficial no portal do CFM'), link(r.url_pdf, 'PDF')].forEach(function (a) { if (a) ligacoes.append(a); });
  if (ligacoes.firstChild) c.append(ligacoes);
  return c;
}
