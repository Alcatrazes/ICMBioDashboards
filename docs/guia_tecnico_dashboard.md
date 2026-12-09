# Guia Técnico e Operacional — Painel NGI Alcatrazes (`ICMBioDashboards`)

Documentação de referência para manutenção do site publicado no **GitHub Pages** ([`index.html`](https://alcatrazes.github.io/ICMBioDashboards/)) e de suas integrações com **Google Sheets**, **Google Apps Script**, **Zotero**, **iNaturalist**, **Google Drive** e **estação meteorológica**.

> **E-mail oficial configurado para recebimentos e contato:** `pesquisasalcatrazes@gmail.com`

---

## 1. Arquitetura Geral do Sistema

O painel é um **site estático de página única (`index.html`)** hospedado no GitHub Pages. Como páginas estáticas não possuem servidor próprio para gravar dados nem enviar e-mails silenciosamente em segundo plano, o painel se conecta diretamente a APIs públicas de leitura e usa o **Google Apps Script** como ponte segura para leitura/gravação nas planilhas e disparo de e-mails.

```mermaid
flowchart LR
  User["Visitante / Pesquisador<br>(GitHub Pages: index.html)"]

  User -- "GET ?action=getData<br>e POST formulários" --> GAS_Esp["Apps Script 1<br>ListaEspeciesNGI<br>(SCRIPT_URL)"]
  GAS_Esp -- "Lê Geral_Atualizada<br>Grava registros/colaboradores/<br>comentários/taxonomia" --> Sheet_Esp["Planilha 1: Lista de Espécies<br>(105nFkb90...)"]
  GAS_Esp -- "MailApp.sendEmail<br>(todos os 5 formulários;<br>newResearchWork SEM gravar)" --> Email["pesquisasalcatrazes@gmail.com"]

  User -- "API pública Zotero (APA)" --> Zotero["Zotero Grupo 5865594<br>(E5XE7XPQ / V7BYTPZ4)"]
  User -- "gviz/tq (gid=1659609128)" --> Sheet_Trab["Planilha 2: Pesquisas_Alcatrazes<br>(1C6hBEC93...)"]
  User -- "Link externo Google Forms" --> GForm["Formulário de Pesquisa<br>(1iUVX3Uz...)"]
  GForm -- "Grava resposta" --> Sheet_Trab
  Sheet_Trab -- "Gatilho onFormSubmit<br>BibliotecaZotero.gs" --> Email

  User -- "API v1 pública" --> Inat["iNaturalist<br>(arquipelago-de-alcatrazes)"]
  User -- "fetch JSON local" --> Est["dados/estacao_resumo.json<br>(atualizar_estacao.py)"]
```

---

## 2. Inventário de IDs, URLs e Arquivos

| Componente | Identificador / URL | Onde é usado |
| :--- | :--- | :--- |
| **Site publicado (GitHub Pages)** | `https://alcatrazes.github.io/ICMBioDashboards/` | `index.html` na raiz do repositório |
| **Planilha 1 — Espécies** | `105nFkb90I3Il6Qjx4qId5WA1IZWxAqYS-RldKAIgSyg` | `SHEET_ID` no `index.html` (`Visão Geral`, `Lista de Espécies`, `Sobre`) |
| **Apps Script 1 — Web App (`SCRIPT_URL`)** | `https://script.google.com/macros/s/AKfycbwHg59hnT1owEvqr83CnYg3VFHKt6sByh0z7cKZGewqAP_Wg-_B0al7SoM1sDL9IZMpoQ/exec` | `SCRIPT_URL` no `index.html` (`Dashboard_NGI_Alcatrazes.gs`) |
| **Aba de histórico no painel (`Sobre`)** | `gid=1214576372` (`Atualizacoes_planilhas` na Planilha 1) | `loadAtualizacoesDirect()` no `index.html` |
| **Planilha 2 — Trabalhos (`Pesquisas_Alcatrazes`)** | `1C6hBEC93vkaMs_bqhycmO7BxfWRzr8GRiM1T0xfV7kw` | `ZOT_TAGS_SHEET_ID` no `index.html` (`Lista de Trabalhos`) |
| **Aba dicionário de tags (`listaTags`)** | `gid=1659609128` (na Planilha 2) | `ZOT_TAGS_GID` no `index.html` e `BibliotecaZotero.gs` |
| **Apps Script 2 — Trabalhos (`Pesquisas_Alcatrazes`)** | `https://script.google.com/macros/s/AKfycbwLZ7TYmjg43elWLuLCxMe5KEQXrRcsN1Wy_GwIipgQLZ92sPb8tdcck9zH8OlX06s-/exec` | Menus internos da planilha, sincronia Zotero/Drive e gatilho de e-mail do Google Forms (`BibliotecaZotero.gs` + `Menu.gs`) |
| **Zotero — Grupo** | `5865594` (`T35XCM4X` coleção raiz na planilha) | `ZOTERO_GROUP_ID` no `index.html` e `Config` da Planilha 2 |
| **Zotero — Coleções exibidas no site** | `E5XE7XPQ` (*Trabalhos Alcatrazes*) e `V7BYTPZ4` (*Documentos Oficiais*) | `ZOTERO_COLLECTIONS` no `index.html` |
| **Google Forms — Pesquisa Científica** | `https://docs.google.com/forms/d/1iUVX3UzTiN0BN5CluR3dPcfXKNVlVORL6S71G7Z1lGY/viewform` | Botão superior da aba *Pesquisa Científica* (`#ct-pesquisa`) |
| **Pasta Drive — PDFs Zotero** | `1czVmMOOStXGEhWEvoFUovCUjBR6fAH9F` (`Biblioteca_trabalhos`) | `Pasta_Biblioteca_PDFs` na Planilha 2 |
| **Pasta Drive — Estação Meteorológica** | `1G4olW-N9WB_tEPiYpBKa28AeUfnCrS6c` | `DRIVE_FOLDER_URL` em `atualizar_estacao.py` |
| **Projeto iNaturalist** | `arquipelago-de-alcatrazes` | `INAT_PROJECT_SLUG` no `index.html` |
| **E-mail oficial / notificações** | `pesquisasalcatrazes@gmail.com` | `index.html`, `Dashboard_NGI_Alcatrazes.gs` e `BibliotecaZotero.gs` |

---

## 3. Como cada Aba do Painel (`index.html`) Funciona

### 3.1. `Visão Geral` (`#page-overview`) e `Lista de Espécies` (`#page-lista`)
- **Origem dos dados:** `loadData()` faz `GET` em `SCRIPT_URL?action=getData`, que lê a aba `Geral_Atualizada` da Planilha 1 (`105nFkb90...`) com atualização automática em segundo plano a cada 5 minutos.
- **Treemap e KPIs (`Visão Geral`):** filtros por `Grupo`, `Subgrupo`, listas de ameaça (`IUCN`, `MMA`, `SP`), `Especial` (*Endêmicas*, *Exóticas*, *Ameaçadas*) e busca textual. O botão `Fotos` abre a galeria do iNaturalist para o grupo.
- **Tabela (`Lista de Espécies`):**
  - Filtros laterais por busca, espécie (múltipla seleção), grande grupo, subgrupo, grupo específico, família, gênero, nome popular, ameaça, ilhas e especiais.
  - **Resumo retrátil (`#lista-summary-toggle`):** inicia recolhido mostrando o total filtrado (`X de Y espécies`, famílias, endêmicas, ameaçadas) e expande ao clicar em `Ver resumo ▾` exibindo os cartões de KPI e composição por grande grupo (*sem quebra por ilhas, mantendo foco institucional*).
  - **Chips ativos (`#lista-active-chips`):** exibem acima da tabela tudo o que está marcado na barra lateral para remoção rápida com 1 clique.
  - **Fotos:** clicar em qualquer linha abre a galeria de observações do iNaturalist para a espécie (`abrirGaleriaInaturalist`).
  - **Exportação:** botão `⬇ Baixar CSV` exporta somente as colunas visíveis e linhas filtradas (`especies_alcatrazes.csv`).

### 3.2. `Lista de Trabalhos` (`#page-referencias`)
- **Origem dos dados:** busca diretamente da API pública do Zotero (`api.zotero.org/groups/5865594/collections/{col}/items/top?include=bib,data&style=apa`) para as duas abas superiores:
  - `E5XE7XPQ` — **Trabalhos Alcatrazes**
  - `V7BYTPZ4` — **Documentos Oficiais**
- **Padrão bibliográfico:** configurado fixamente em **APA** (`style = 'apa'`).
- **Estrutura das palavras-chave em 9 categorias:**
  - Sincronizada em tempo real via `gviz/tq` com a aba `listaTags` (`gid=1659609128`) da Planilha 2 (`loadZoteroTagTaxonomy()`), usando `ZOT_TAXONOMY_FALLBACK` como garantia imediata caso a planilha falhe ou demore:
    1. `Ambiente`
    2. `Escala espacial`
    3. `Grandes áreas`
    4. `Espécies importantes`
    5. `Ameaça / Oportunidade`
    6. `Grupo biodiversidade`
    7. `Espécies e grupos-alvo`
    8. `Classificação`
    9. `Subáreas`
  - **Omissões intencionais:** a categoria `Colecao` não aparece nos filtros (pois já há a separação por coleções no topo), e tags internas iniciadas com `_` (ex.: `_sem_pdf`) são ocultadas tanto dos menus quanto dos cards.
  - **Lógica de busca:** **OU** dentro da mesma categoria (ex.: `marinho` ou `terrestre`) e **E** entre categorias diferentes (ex.: `marinho` + `alcatrazes` + `coral-sol`). Comparações usam `normZotTag()` (insensível a maiúsculas e acentos).
- **Filtros de busca e ano:** barra única unificada com busca textual (`#zot-search`), ordenação (`#zot-sort`) e campo único de ano ou intervalo (`#zot-year-range`, aceitando `2022`, `2015-2025`, `2020-`, `-2018`).
- **Resumo retrátil + Gráfico por ano (`#zot-summary-toggle` / `#zot-year-chart`):** recolhido por padrão; ao expandir, mostra cartões (`Trabalhos`, `Período`, `Ambiente e tipos principais`) e botão `📊 Gráfico por ano` com barras clicáveis para filtrar por um ano específico.

### 3.3. `Ciência Cidadã`, `Monitoramento` e `Sobre`
- **`Ciência Cidadã` (`#page-inaturalist`):** consulta a API v1 do iNaturalist (`arquipelago-de-alcatrazes`) para estatísticas de observações, espécies, observadores e galeria filtrável.
- **`Monitoramento` (`#page-monitoramento`):** carrega os arquivos estáticos `dados/estacao_resumo.json` e `dados/dados_brutos_estacao.zip` do repositório GitHub, gerados pelo script Python `atualizar_estacao.py` (via GitHub Actions ou execução local) a partir da pasta do Drive `1G4olW-N9WB_tEPiYpBKa28AeUfnCrS6c`.
- **`Sobre` (`#page-sobre`):** apresenta contexto das UCs, contato oficial (`pesquisasalcatrazes@gmail.com`), mapa interativo e tabelas de fontes/histórico lidas via `gviz/tq` da aba `Atualizacoes_planilhas` (`gid=1214576372`).

---

## 4. Integração 1 — Planilha de Espécies & Formulários `Colabore` (`Dashboard_NGI_Alcatrazes.gs`)

Arquivo de código no Apps Script da Planilha 1 (`105nFkb90I3Il6Qjx4qId5WA1IZWxAqYS-RldKAIgSyg`, projeto `ListaEspeciesNGI`):
- **Web App (`SCRIPT_URL`):** `https://script.google.com/macros/s/AKfycbwHg59hnT1owEvqr83CnYg3VFHKt6sByh0z7cKZGewqAP_Wg-_B0al7SoM1sDL9IZMpoQ/exec`

### Como os 5 formulários da aba `🌿 Colabore` são tratados (`okForm` → `postToSheet` → `doPost`)

| Formulário no HTML (`successId`) | `action` enviada | O que o Apps Script faz | E-mail para `pesquisasalcatrazes@gmail.com` |
| :--- | :--- | :--- | :--- |
| **Enviar Novo Registro** (`ok-reg`) | `newRecord` | Grava na aba `Novos_Registros` (Planilha 1) | Sim, com resumo + foto JPEG otimizada anexada (se enviada) |
| **Enviar Trabalho ao NGI** (`ok-pesquisa`) | `newResearchWork` | **NÃO grava em nenhuma planilha** (`sendResearchWorkEmailOnly`) | Sim, envio direto com `Corpo_Email` + arquivo anexado (até 15 MB) |
| **Cadastro de Colaborador** (`ok-col`) | `newCollaborator` | Grava na aba `Colaboradores` (Planilha 1) | Sim, com dados do colaborador |
| **Sugestão Taxonômica** (`tx-ok`) | `newTaxoSuggestion` | Grava na aba `Sugestoes_Taxonomicas` (Planilha 1) | Sim, com táxon afetado e justificativa |
| **Comunicação / Dúvidas** (`ok-com`) | `newComment` | Grava na aba `Comentarios` (Planilha 1) | Sim, com tipo e mensagem |

### Proteções embutidas no envio de e-mail
- **`isValidEmail_()`:** só preenche `replyTo` se o e-mail informado pelo visitante tiver formato válido (`algo@dominio.ext`), evitando que testes ou digitações incompletas quebrem o `MailApp.sendEmail()`.
- **`sendMailSafe_()`:** se um anexo falhar (ex.: tamanho perto do limite do Gmail), registra no `Logger` e reenvia automaticamente o e-mail apenas com o texto + aviso da falha do anexo, para a submissão nunca ser perdida.
- **Limite de anexo em `Enviar Trabalho`:** configurado em **15 MB** no HTML (porque a codificação Base64 aumenta ~33% o tamanho, ficando próximo do limite de ~25 MB aceito pelo `MailApp`).
- **Exibição de erros no navegador:** `postToSheet()` retorna `{ ok, error }` e mostra o detalhe do erro no toast vermelho caso o backend retorne `success: false` ou HTTP diferente de 200.

---

## 5. Integração 2 — Planilha de Trabalhos / `Pesquisas_Alcatrazes` (`BibliotecaZotero.gs` + `Menu.gs`)

Arquivo de código no Apps Script da Planilha 2 (`1C6hBEC93vkaMs_bqhycmO7BxfWRzr8GRiM1T0xfV7kw`):
- **Web App associado:** `https://script.google.com/macros/s/AKfycbwLZ7TYmjg43elWLuLCxMe5KEQXrRcsN1Wy_GwIipgQLZ92sPb8tdcck9zH8OlX06s-/exec` *(uso interno / opcional; o `index.html` público não envia `POST` para ela porque o painel lê Zotero/Gviz diretamente e o formulário `ok-pesquisa` não grava em planilha)*.

### Abas e funções principais
- **Menu `📚 Biblioteca Zotero` (`Menu.gs`):**
  1. `⚙️ 1. Criar / Verificar aba Config` (`garantirAbaConfig`): mantém os links das pastas do Drive e IDs do Zotero (`5865594` / `T35XCM4X`).
  2. `🔄 2. Atualizar itens do Zotero` (`atualizarDoZotero`): busca os itens da coleção no Zotero, classifica automaticamente as tags nas 10 categorias da aba `listaTags` e grava em `Artigos_compilados_Zotero` preservando links já existentes.
  3. `🔗 3. Vincular PDFs do Drive` (`vincularPdfsDrive`): varre `Biblioteca_trabalhos` (`1czVmMOOStXGEhWEvoFUovCUjBR6fAH9F`) casando pasta de 8 letras (`Storage Folders`) ou nome do PDF, preenchendo `PDF_no_Drive`, `link_pdf_drive` e `link_pasta_drive`.
  4. `🏷️ 4. Atualizar listaTags do Zotero` (`atualizarListaTagsDoZotero`): compara tags ativas no Zotero contra `listaTags`, preenche `novas_tags_zotero` e gera `Tags_Dashboard_Resumo`.
- **Aba `LEIA_ME` (`criarAbaLeiaMe`):** guia visual de operação na primeira aba da planilha.
- **Notificação do Google Forms (`notificarNovoFormularioPesquisa`):** instalada como gatilho `Ao enviar formulário` via `instalarGatilhoEmailFormularioPesquisa()`. Toda nova resposta enviada pelo botão **Formulário de pesquisa (abrir) ↗** grava na planilha `Pesquisas_Alcatrazes` e dispara um resumo por e-mail para `pesquisasalcatrazes@gmail.com`.

---

## 6. Regras de Ouro e Checklist de Manutenção (Importante!)

### 1. Atualizar Apps Script publicado ≠ apenas clicar em "Salvar"
No Google Apps Script, salvar alterações no editor **não atualiza** o endereço `/exec` usado pelo site no GitHub. Sempre que alterar `Dashboard_NGI_Alcatrazes.gs`:
1. Clique em **Implantar → Gerenciar implantações**.
2. Clique no ícone de **lápis (✏️ Editar)** da implantação ativa.
3. Em **Versão**, selecione **Nova versão** e clique em **Implantar**.
> ⚠️ **Atenção:** evite clicar em *"Nova implantação"* quando já existe uma URL configurada no site, porque *"Nova implantação"* gera uma URL `/exec` nova e o `index.html` continuaria chamando a URL antiga (até você atualizar `SCRIPT_URL` no `index.html`).

### 2. Permissões obrigatórias do Web App (`SCRIPT_URL`)
Em **Implantar → Gerenciar implantações**, mantenha sempre:
- **Executar como:** `Eu` *(conta proprietária da planilha)*
- **Quem tem acesso:** **`Qualquer pessoa`** *(se ficar "Somente eu" ou restrito à conta Google, o navegador dos visitantes bloqueia por CORS e mostra erro ao enviar).*

### 3. Autorizar envio de e-mails e gatilhos
- Após atualizar o código de e-mail pela primeira vez no Apps Script 1, execute **`testarEnvioEmail`** manualmente no editor para aceitar a permissão `MailApp` e confirmar o recebimento em `pesquisasalcatrazes@gmail.com`.
- Na Planilha 2, confira em **Acionadores** (ícone ⏰) se `notificarNovoFormularioPesquisa` aparece com evento **Da planilha → Ao enviar formulário**.
- Evite usar `SpreadsheetApp.getUi().alert(...)` em funções pensadas para rodar direto pelo editor do Apps Script (pois o alerta abre na aba da planilha e deixa o log do editor girando até alguém clicar OK lá).

### 4. Como alterar o e-mail de destino no futuro
Se precisar mudar `pesquisasalcatrazes@gmail.com` um dia, atualize estes **3 lugares**:
1. `index.html` no GitHub (4 ocorrências nos textos/links `mailto:`);
2. `Dashboard_NGI_Alcatrazes.gs` (constante `EMAIL_DESTINO_NGI`) + publicar **Nova versão**;
3. `BibliotecaZotero.gs` (variável `emailDestino` dentro de `notificarNovoFormularioPesquisa`).

### 5. Como adicionar novas palavras-chave na aba `Lista de Trabalhos`
Não é necessário editar o `index.html`:
1. Aplique a tag no **Zotero**;
2. Cadastre exatamente o mesmo texto na coluna da categoria correspondente na aba **`listaTags`** da Planilha 2 (`Pesquisas_Alcatrazes`);
3. A página **Lista de Trabalhos** passa a reconhecer a nova tag automaticamente via `gviz/tq` (o código embutido no HTML serve apenas de fallback caso a planilha esteja indisponível).
*(Tags que ainda não estiverem em `listaTags` aparecem temporariamente no menu `Outras palavras-chave` no site e na coluna `novas_tags_zotero` ao rodar o botão `🏷️ 4` da planilha).*

---

## 7. Solução Rápida de Problemas

| Sintoma | Causa mais provável | Como resolver |
| :--- | :--- | :--- |
| **`Erro ao enviar`** no formulário do site | `SCRIPT_URL` no `index.html` aponta para uma implantação antiga, ou Web App sem acesso `Qualquer pessoa` | Conferir URL em *Gerenciar implantações*, publicar *Nova versão* e checar `Execuções` no Apps Script |
| **Planilha grava, mas e-mail não chega** | Faltou publicar *Nova versão* após editar `EMAIL_DESTINO_NGI`, permissão `MailApp` não autorizada, ou caiu em Spam | Rodar `testarEnvioEmail()` no editor, verificar caixa de Spam e checar erros na aba *Execuções* |
| **Gatilho do Google Forms não avisa** | Acionador `onFormSubmit` ausente ou sem autorização na conta dona do gatilho | Abrir *Acionadores (⏰)* na Planilha 2; se faltar, rodar `instalarGatilhoEmailFormularioPesquisa()` |
| **Nova tag do Zotero foi para `Outras palavras-chave`** | A tag ainda não consta na aba `listaTags` (ou foi digitada com grafia diferente) | Rodar `🏷️ 4. Atualizar listaTags do Zotero` na Planilha 2 e mover/padronizar na coluna certa de `listaTags` |
| **Aba `Monitoramento` sem dados** | `dados/estacao_resumo.json` não foi gerado/atualizado no repositório | Rodar o workflow `Atualizar dados da estação meteorológica` em *Actions* no GitHub (ou executar `atualizar_estacao.py`) |
