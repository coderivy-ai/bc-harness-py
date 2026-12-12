/*
 * English copy for the bc-harness life-cycle document (2026-12-11): 'PAGE N', '(continued)',
 * and 'bc-harness-py' added to PRODUTOS. Otherwise as in the technical-document-layout skill.
 *
 * Documento técnico Coder Ivy: monta as páginas A4 a partir do <article class="documento">.
 *
 * O HTML traz o texto corrido, bloco a bloco, dentro de <article class="documento">. Este script:
 *   1. espera as fontes e as imagens carregarem (as medidas dependem delas);
 *   2. distribui os blocos em páginas <section class="pagina">, com cabeçalho e rodapé;
 *   3. leva para a página seguinte o bloco que não cabe, junto com o título de seção ou o parágrafo
 *      terminado em ":" que vem logo antes dele (um título nunca fica sozinho no pé da página);
 *      tabela não muda de página inteira: as linhas que cabem ficam e o resto continua na página
 *      seguinte, com o cabeçalho repetido e a legenda "Tabela N (continuação) ·";
 *   4. numera as páginas e confere o resultado.
 *
 * Dados do documento, nos atributos do <body>:
 *   data-produto  nome do produto no cabeçalho, à direita (veja PRODUTOS)
 *   data-data     data por extenso no rodapé, à esquerda ("4 de dezembro de 2026")
 *
 * Quebra forçada: <div class="quebra"></div> entre dois blocos começa uma página nova.
 *
 * Conferência, lida pelo imprimir_pdf.py (--dump-dom) e visível na tela:
 *   body[data-pronto="sim"]     as páginas estão montadas
 *   body[data-paginas]          quantas páginas saíram
 *   body[data-estouro]          páginas cujo conteúdo passa do limite ("nenhum" se nenhuma)
 *   body[data-avisos]           regras do padrão que não foram seguidas ("nenhum" se nenhuma)
 */
(function () {
  var PRODUTOS = ['bc-harness-py', 'Coder App', 'Coder Shelf', 'Coder Engage', 'Coder Connector', 'Coder Chat', 'Coder Search'];
  var LIMITE = 1071 - 16;   // o conteúdo termina 16 px acima do fio do rodapé (y 1071)
  var LOGO = 'assets/logo-coder-ivy.png';

  var body = document.body;
  var fonte = document.querySelector('article.documento');
  if (!fonte) { body.dataset.avisos = 'falta o <article class="documento">'; body.dataset.pronto = 'sim'; return; }

  function novaPagina(continua) {
    var p = document.createElement('section');
    p.className = 'pagina' + (continua ? ' continua' : '');
    p.innerHTML =
      '<header class="cabecalho"><img class="logo" alt="Coder Ivy"><span class="produto"></span></header>' +
      '<main class="conteudo"></main>' +
      '<footer class="rodape"><span class="data"></span><span class="numero"></span></footer>';
    p.querySelector('.logo').src = LOGO;
    p.querySelector('.produto').textContent = body.dataset.produto || '';
    p.querySelector('.data').textContent = body.dataset.data || '';
    fonte.parentNode.insertBefore(p, fonte);
    return p;
  }

  function fim(pagina) {
    return pagina.querySelector('.conteudo').getBoundingClientRect().bottom - pagina.getBoundingClientRect().top;
  }

  // Blocos que precisam ficar na mesma página do bloco seguinte
  function prende(el) {
    if (!el) return false;
    if (el.tagName === 'H2' || el.classList.contains('categoria') || el.classList.contains('titulo')) return true;
    return el.tagName === 'P' && /:\s*$/.test(el.textContent);
  }

  // Tabela que não cabe: as linhas que cabem ficam nesta página e o resto vira um bloco novo, com o mesmo
  // cabeçalho e a legenda "Tabela N (continuação) ·". Devolve esse bloco, ou null se não der para partir
  // (menos de MIN_LINHAS linhas caberiam aqui, ou sobraria uma linha só para a página seguinte).
  var MIN_LINHAS = 3;
  function partirTabela(bloco, pagina) {
    if (!bloco.classList.contains('tabela-bloco')) return null;
    var corpo = bloco.querySelector('tbody');
    if (!corpo) return null;
    var linhas = Array.prototype.slice.call(corpo.children);
    var saem = [];
    while (linhas.length && fim(pagina) > LIMITE) { var tr = linhas.pop(); saem.unshift(tr); tr.remove(); }
    if (saem.length === 1 && linhas.length > MIN_LINHAS) { var mais = linhas.pop(); saem.unshift(mais); mais.remove(); }
    if (linhas.length < MIN_LINHAS || saem.length < 2) {
      saem.forEach(function (tr) { corpo.appendChild(tr); });   // não compensa partir: devolve as linhas
      return null;
    }
    var resto = bloco.cloneNode(true);
    resto.removeAttribute('id');
    resto.classList.add('continuacao');
    var corpoResto = resto.querySelector('tbody');
    corpoResto.innerHTML = '';
    saem.forEach(function (tr) { corpoResto.appendChild(tr); });
    var rotulo = resto.querySelector('.legenda b');
    if (rotulo && !/continued/.test(rotulo.textContent)) rotulo.textContent = rotulo.textContent.replace(/\s*·?\s*$/, ' (continued) ·');
    return resto;
  }

  function paginar() {
    var blocos = Array.prototype.slice.call(fonte.children);
    var pagina = novaPagina(false);
    var conteudo = pagina.querySelector('.conteudo');
    function virarPagina() { pagina = novaPagina(true); conteudo = pagina.querySelector('.conteudo'); }
    for (var i = 0; i < blocos.length; i++) {
      var bloco = blocos[i];
      if (bloco.classList.contains('quebra')) {
        bloco.remove();
        if (conteudo.children.length) virarPagina();
        continue;
      }
      conteudo.appendChild(bloco);
      if (fim(pagina) <= LIMITE) continue;
      // Não coube. Tabela: parte aqui mesmo, e o resto entra como o próximo bloco
      var resto = partirTabela(bloco, pagina);
      if (resto) { blocos.splice(i + 1, 0, resto); virarPagina(); continue; }
      if (conteudo.children.length === 1) continue;   // sozinho na página e maior que ela: estoura e é avisado
      // O bloco vai para uma página nova, com o que estiver preso a ele
      var levar = [bloco];
      var antes = bloco.previousElementSibling;
      while (prende(antes) && antes !== conteudo.firstElementChild) { levar.unshift(antes); antes = antes.previousElementSibling; }
      virarPagina();
      levar.forEach(function (el) { conteudo.appendChild(el); });
      if (fim(pagina) > LIMITE) {   // ainda não cabe numa página inteira: se for tabela, parte aqui
        resto = partirTabela(bloco, pagina);
        if (resto) { blocos.splice(i + 1, 0, resto); virarPagina(); }
      }
    }
    fonte.remove();
  }

  function numerarEConferir() {
    var paginas = document.querySelectorAll('.pagina');
    var estouros = [];
    var avisos = [];
    paginas.forEach(function (pagina, i) {
      pagina.querySelector('.rodape .numero').textContent = 'PAGE ' + (i + 1);
      var f = fim(pagina);
      pagina.dataset.fim = Math.round(f);
      if (f > LIMITE) { estouros.push(i + 1); pagina.classList.add('estouro'); }
    });
    var produto = body.dataset.produto || '';
    if (PRODUTOS.indexOf(produto) < 0) avisos.push('produto "' + produto + '" fora da lista: ' + PRODUTOS.join(', '));
    if (!body.dataset.data) avisos.push('falta a data (data-data no body)');
    var primeira = paginas[0] && paginas[0].querySelector('.conteudo');
    if (!primeira || !primeira.firstElementChild || !primeira.firstElementChild.classList.contains('categoria')) avisos.push('o documento não começa pela categoria (p.categoria)');
    if (!primeira || !primeira.querySelector('.titulo')) avisos.push('falta o título (h1.titulo)');
    var figuras = document.querySelectorAll('.figura');
    figuras.forEach(function (fig, i) {
      var legenda = fig.querySelector('.legenda');
      if (!legenda) avisos.push('figura ' + (i + 1) + ' sem legenda');
      else if (legenda.getBoundingClientRect().height > 16 * 2 + 1) avisos.push('legenda da figura ' + (i + 1) + ' com mais de 2 linhas');
    });
    document.querySelectorAll('.conteudo img').forEach(function (img) {
      if (!img.complete || !img.naturalWidth) avisos.push('imagem não carregou: ' + img.getAttribute('src'));
    });
    body.dataset.paginas = paginas.length;
    body.dataset.estouro = estouros.join(',') || 'nenhum';
    body.dataset.avisos = avisos.join(' | ') || 'nenhum';
  }

  // As medidas só valem com as fontes e as imagens carregadas
  var fontes = ['700 16px "Red Hat Display"', '400 16px "Red Hat Text"', '400 16px "Red Hat Mono"', '700 16px "Outfit"']
    .map(function (f) { return document.fonts.load(f); });
  var imagens = Array.prototype.slice.call(fonte.querySelectorAll('img')).map(function (img) {
    return img.decode ? img.decode().catch(function () {}) : Promise.resolve();
  });
  Promise.all(fontes.concat(imagens)).then(function () { return document.fonts.ready; }).then(function () {
    paginar();
    numerarEConferir();
    body.dataset.pronto = 'sim';
  });
})();
