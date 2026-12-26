/* O campo 'aviso' é escrito para o modelo: cita parâmetro, campo e comando. O cartão é lido por uma pessoa,
 * então troca esses trechos aqui. O texto da resposta não muda. tests/test_widgets.py passa os avisos reais
 * do servidor por esta função e falha se algum termo técnico sobrar. */
function avisoParaPessoa(aviso, mostrados) {
  if (!aviso) return '';
  var quantos = mostrados === 1 ? 'só a primeira' : 'as ' + mostrados + ' primeiras';
  return [
    [/Casaram (\d+) resoluções e estão aqui .*?aumente 'limite' para ver mais\./,
     'São $1 resoluções que casam com o tema, e o cartão mostra ' + quantos + '. Para ver mais, é só pedir.'],
    [/Casaram (\d+) resoluções no período e estão aqui .*?encurte 'dias' para ver as demais\./,
     'São $1 resoluções no período, e o cartão mostra ' + quantos + '. Para ver mais, é só pedir.'],
    [/A busca casa qualquer palavra do tema.*?'quantas tratam disso'\./,
     'O total conta as resoluções que citam qualquer palavra do tema, mesmo as que não tratam do assunto.'],
    [/Atenção: há resultado com suspensão marcada.*?confirme na URL oficial\./,
     'Atenção: há resolução com suspensão marcada. Para quem vai aplicar, suspensa vale como revogada: confirme no texto oficial.'],
    [/Nenhum destes resultados tem o texto integral na base.*?antes de afirmar o que a norma diz\./,
     'Nenhum destes resultados tem o texto integral na base: a busca comparou só a ementa. Abra o texto oficial antes de afirmar o que a norma diz.'],
    [/Há resultado cujo 'revogada_por' aponta.*?Confirme na URL de origem\./,
     'Há resolução marcada como revogada por outra que não existe: o portal do CFM erra o ano nesses casos. A provável, quando aparece, é inferência nossa: confirme no texto oficial.'],
    [/O tema foi lido como o número de uma resolução.*?vem marcada no resultado\./,
     'Você buscou pelo número, então a resolução aparece mesmo que esteja revogada, com a revogação marcada.'],
    [/ Rode 'cfm-cli sync' antes de consultar\./, ''],
    [/provavelmente há um sync em andamento/, 'provavelmente porque está sendo atualizada'],
    [/O parâmetro 'dias' precisa ser maior que zero\./, 'Peça um período de pelo menos 1 dia.'],
    [/a ementa e a URL de origem/, 'a ementa e o link de origem']
  ].reduce(function (texto, troca) { return texto.replace(troca[0], troca[1]); }, aviso).replace(/\s+/g, ' ').trim();
}
