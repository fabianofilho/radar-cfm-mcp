/* Lista de monitorar_novas_resolucoes. Total zero com muitas resoluções sem data é "não sei", não "nada foi publicado". */
var TITULO = 'Novas resoluções do CFM';

function desenhar(d) {
  raiz.replaceChildren();
  var cab = cabecalho(TITULO);
  if (!d) { raiz.append(cab, el('div', 'vazio', 'Sem dados para mostrar.')); return; }
  if (d.recado) { raiz.append(cab, recado(d.recado)); return; }
  cab.append(el('span', 'sub', 'Últimos ' + d.dias + ' dias'));
  raiz.append(cab);
  var lista = d.resultados || [];
  if (d.aviso) raiz.append(faixa(avisoParaPessoa(d.aviso, Math.min(lista.length, LIMITE_CARTOES)), 'aviso'));
  var corpo = el('div', 'corpo');
  if (!lista.length) {
    var semData = d.sem_data_publicacao || 0;
    corpo.append(el('div', 'vazio', semData
      ? 'Nenhuma resolução datada no período, mas ' + semData + ' da base não têm data e ficam fora deste filtro: não sei se saiu alguma, o que não é o mesmo que nada ter sido publicado.'
      : 'Nenhuma resolução datada no período.'));
  }
  emPartes(corpo, lista.slice(0, LIMITE_CARTOES), function (r) { return cartaoResolucao(r, true); });
  raiz.append(corpo);
  var pe = el('div', 'pe');
  pe.append(el('div', 'fonte', FRASE_FONTE));
  var n = typeof d.total === 'number' ? d.total : lista.length;
  var qtd = 'O cartão traz ' + Math.min(lista.length, LIMITE_CARTOES) + ' de ' + n + ' resoluções do período, das mais recentes para trás.';
  if (lista.length > LIMITE_CARTOES) qtd += ' O texto da resposta traz todas as ' + lista.length + ' retornadas.';
  else if (d.truncado) qtd += ' As demais existem e não estão aqui.';
  pe.append(el('div', '', qtd));
  if (d.sem_data_publicacao) pe.append(el('div', '', d.sem_data_publicacao + ' resoluções da base não têm data de publicação e ficam fora desta lista.'));
  raiz.append(pe);
}

Ponte.iniciar({
  nome: 'radar-cfm-mcp-monitor',
  aoResultado: desenhar,
  aoCancelar: function () { raiz.replaceChildren(cabecalho(TITULO), el('div', 'vazio', 'A consulta foi cancelada.')); },
  aoSemHost: function () { if (!raiz.firstChild) desenhar(null); }
});
raiz.append(cabecalho(TITULO), el('div', 'vazio', 'Consultando...'));
