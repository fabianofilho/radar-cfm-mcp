/* Cartões de consultar_resolucao_cfm. Tudo o que aparece veio no resultado da ferramenta. */
var TITULO = 'Resoluções do CFM';

function desenhar(d) {
  raiz.replaceChildren();
  var cab = cabecalho(TITULO);
  if (!d) { raiz.append(cab, el('div', 'vazio', 'Sem dados para mostrar.')); return; }
  if (d.recado) { raiz.append(cab, recado(d.recado)); return; }
  cab.append(el('span', 'sub', d.tema ? 'Tema: ' + d.tema : ''));
  raiz.append(cab);
  var lista = d.resultados || [];
  if (d.aviso) raiz.append(faixa(avisoParaPessoa(d.aviso, Math.min(lista.length, LIMITE_CARTOES)), 'aviso'));
  var corpo = el('div', 'corpo');
  if (!lista.length) corpo.append(el('div', 'vazio', 'Nenhuma resolução casa com este tema na base.'));
  emPartes(corpo, lista.slice(0, LIMITE_CARTOES), function (r) { return cartaoResolucao(r, false, r === lista[0]); });
  raiz.append(corpo);
  var pe = el('div', 'pe');
  pe.append(el('div', 'fonte', FRASE_FONTE));
  var n = typeof d.total === 'number' ? d.total : lista.length;
  var qtd = 'O cartão traz ' + Math.min(lista.length, LIMITE_CARTOES) + ' de ' + n + ' resoluções que casam com o tema.';
  if (lista.length > LIMITE_CARTOES) qtd += ' O texto da resposta traz todas as ' + lista.length + ' retornadas.';
  else if (d.truncado) qtd += ' As demais existem e não estão aqui.';
  pe.append(el('div', '', qtd));
  pe.append(el('div', '', 'A vigência vem da marcação do portal do CFM, que só estrutura a revogação.'));
  raiz.append(pe);
}

Ponte.iniciar({
  nome: 'radar-cfm-mcp-consulta',
  aoResultado: desenhar,
  aoCancelar: function () { raiz.replaceChildren(cabecalho(TITULO), el('div', 'vazio', 'A consulta foi cancelada.')); },
  aoSemHost: function () { if (!raiz.firstChild) desenhar(null); }
});
raiz.append(cabecalho(TITULO), el('div', 'vazio', 'Consultando...'));
