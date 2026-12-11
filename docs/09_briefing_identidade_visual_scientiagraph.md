# Briefing Estratégico de Identidade Visual e Produto Digital — ScientiaGraph

**Produto:** ScientiaGraph (`v0.1.0` → Fase 2: Identidade Visual & Frontend Moderno)  
**Contexto:** PBL 3 — *Análise de Redes Sociais e de Informação* (ARSI) · PPGCI / Universidade Federal do Espírito Santo (UFES)  
**Escopo deste documento:** Respostas consolidadas aos **18 blocos (200 perguntas)** + **15 Diferenciais Semânticos (escala 1–7)** para direcionar a concepção da identidade visual da marca e do sistema de design do webapp **ScientiaGraph**.

---

## Bloco 01 — Origem e essência do projeto

1. **Qual é o nome do produto?**  
   **ScientiaGraph**.

2. **O nome já está definitivamente estabelecido?**  
   Sim. Já está consolidado na documentação canônica, no repositório (`scientiagraph`) e na plataforma em operação (`scientiagraph-pbl3.streamlit.app`).

3. **Existe algum significado por trás dele?**  
   Sim. Une **Scientia** (do latim: ciência, conhecimento sistematizado, rigor epistêmico) e **Graph** (grafo, rede relacional, estrutura matemática de conexões e visualização analítica). O nome expressa literalmente a transformação de metadados bibliográficos heterogêneos em **redes científicas auditáveis**.

4. **Como surgiu a ideia do produto?**  
   Nasceu no contexto do **PBL 3** da disciplina *Análise de Redes Sociais e de Informação* (ARSI), do Programa de Pós-Graduação em Ciência da Informação da Universidade Federal do Espírito Santo (**PPGCI/UFES**), diante da necessidade de investigar longitudinalmente a circulação de autores, instituições e temas em **17 periódicos brasileiros da Ciência da Informação (2015–2025)**.

5. **Qual problema motivou sua criação?**  
   Na pesquisa cientométrica e bibliométrica real, dados coletados de portais OJS, OAI-PMH, Dialnet, SciELO e planilhas chegam com fortes heterogeneidades estruturais (cabeçalhos divergentes, homônimos, ORCIDs duplicados, afiliações não padronizadas, palavras-chave compostas, seções fronteiriças). Ferramentas tradicionais fragmentam o processo em planilhas soltas, scripts não rastreáveis e decisões manuais irreversíveis — comprometendo a **auditabilidade** e a **reprodutibilidade** científica.

6. **Por que esse problema merece ser resolvido?**  
   Porque erros silenciosos de limpeza de dados (como fundir autores homônimos, tratar ausência de afiliação como zero ou alterar originais sem registro) **distorcem conclusões científicas inteiras**. Pesquisas em Ciência da Informação exigem rastreabilidade integral de cada decisão metodológica.

7. **Existe alguma experiência pessoal ou profissional associada à sua origem?**  
   A vivência direta de pesquisa de pós-graduação (Mestrado em Ciência da Informação / UFES) enfrentando na prática a dataficação, auditoria e reconciliação de **7.207 artigos e 17.320 autorias** em múltiplos periódicos — aliada à percepção de que métodos determinísticos, bancos relacionais e IA delimitada podem trabalhar juntos sem sacrificar o controle humano. *(Espaço opcional para o idealizador acrescentar uma nota pessoal sobre sua experiência profissional com auditoria/rigor documental.)*

8. **Qual é o propósito central do projeto?**  
   Oferecer um ambiente integrado onde **ingestão imutável, validação determinística, curadoria humana reversível, análise de redes científicas e publicação reprodutível** convivem com transparência total.

9. **O que você pretende transformar por meio dessa solução?**  
   Transformar a forma como pesquisadores e grupos de estudo conduzem análises de redes científicas: sair do fluxo artesanal, opaco e propenso a erros em planilhas soltas para uma **engenharia científica auditável, colaborativa e 100% reprodutível**.

10. **Se tivesse que explicar a essência do produto em uma única frase, qual seria?**  
    *"ScientiaGraph é uma plataforma científica auditável e reprodutível que transforma metadados bibliográficos brutos em redes de circulação do conhecimento — sob curadoria humana reversível e rigor metodológico."*

---

## Bloco 02 — Compreensão do negócio

11. **Qual é o segmento de atuação?**  
    **Ciência Aberta, Cientometria, Bibliometria, Análise de Redes Sociais e de Informação (ARS/ARSI) e Curadoria de Dados Científicos** (EdTech / ResearchTech acadêmico).

12. **Qual é o modelo de negócio?**  
    Atualmente é um **projeto acadêmico de pesquisa e software científico aberto/institucional**, sem fins lucrativos imediatos, construído com foco em rigor metodológico e reprodutibilidade.

13. **O produto será gratuito, pago, freemium ou institucional?**  
    **Gratuito / institucional / open-science** nesta fase. Futuramente, caso evolua para serviço hospedado para outros PPGs e universidades, pode adotar modelo **institucional** (licenciamento/suporte para programas de pós-graduação, observatórios de ciência e bibliotecas universitárias) ou **freemium** (open-source local gratuito + nuvem gerenciada).

14. **Trata-se de uma solução B2B, B2C, B2G ou híbrida?**  
    Essencialmente **acadêmica/institucional** (mais próxima de **B2G / B2I — Business-to-Institution** no ecossistema de universidades públicas, programas de pós-graduação, agências de fomento e revistas científicas, com uso individual por pesquisadores).

15. **Quem contrata o produto?**  
    Hoje: o próprio grupo de pesquisa / disciplina (PPGCI-UFES). Em expansão futura: coordenações de PPGs, laboratórios de pesquisa, bibliotecas universitárias, observatórios de CT&I e editores científicos.

16. **Quem efetivamente utiliza o produto?**  
    **Pesquisadores, mestrandos, doutorandos, professores orientadores e curadores de dados científicos** trabalhando individualmente ou em equipe sobre um mesmo corpus.

17. **Quem influencia a decisão de contratação?**  
    Docentes da área de Bibliometria/ARS, coordenadores de grupos de pesquisa, avaliadores de periódicos/bancas (que exigem reprodutibilidade e transparência metodológica) e bibliotecários de dados.

18. **O produto está em fase conceitual, MVP, validação ou operação?**  
    Em **operação funcional e validação empírica real** (`v0.1.0`): já processa o corpus completo dos 17 periódicos no Supabase PostgreSQL, está no ar em nuvem colaborativa (Streamlit Cloud) com 35 testes automatizados e entra agora na **Fase 2 — identidade visual e frontend moderno**.

19. **Existe perspectiva de expansão internacional?**  
    Sim. Embora o corpus inicial seja de 17 periódicos brasileiros, toda a arquitetura é **agnóstica de país e idioma**: suporta padrões internacionais (`OJS`, `OAI-PMH`, `ORCID`, `ROR`, `DOI/Crossref`, `OpenAlex`, `GEXF 1.2`, `GraphML`, `ISO 639-1`, `ISO 7064`) e periodizações 100% configuráveis.

20. **Qual é a visão de crescimento para os próximos cinco anos?**  
    Consolidar-se primeiro como referência metodológica e artefato aberto do PBL 3/dissertação (ano 1), evoluir para plataforma web reutilizável por outros grupos de Ciência da Informação e Humanidades Digitais com múltiplos projetos/corpora isolados (anos 2–3), e tornar-se uma ferramenta aberta de referência para auditoria de periódicos OJS e redes científicas na América Latina e no exterior (anos 4–5).

---

## Bloco 03 — Compreensão do webapp

21. **O que exatamente o webapp faz?**  
    Ingere acervos bibliográficos heterogêneos (XLSX, CSV, JSON, ZIP) em camada imutável (Bronze), executa validações determinísticas e auditoria direta contra portais OJS/OAI-PMH, oferece bancadas interativas de curadoria humana reversível e reconciliação com APIs oficiais (Silver), e constrói redes longitudinais, matrizes de similaridade, modelos nulos, quadros abdutivos e pacotes de publicação (Gold).

22. **Quais são suas funcionalidades principais?**  
    - Dashboard de qualidade e completude por periódico (14 regras `VAL-001` a `VAL-014`);
    - Gestão de corpus Bronze (`SHA-256`), divergências metodológicas (`DIV-M1..M8`) e **Auditoria ao vivo de Acervos OJS (`/issue/archive`) e OAI-PMH**;
    - Explorador comparativo **Observado × Normalizado × Proveniência Bloco II × Payload Bruto**;
    - Desambiguação humana multi-evidência de autores;
    - Reconciliação institucional e ponte bidirecional com OpenRefine;
    - Curadoria temática (categorias, termos de autoridade, equivalências, termos compostos);
    - **Estúdio de Curadoria em Lote & APIs Externas** (clustering Fingerprint/N-gram/RapidFuzz com linhas expansíveis variante a variante + ROR, ORCID, Crossref, OpenAlex em cache);
    - Configuração de periodização temporal flexível + execução da Camada Gold e Modelo Nulo (`PCG64`);
    - Visualização das **4 Redes Direcionadas de Movimentação** (coordenadas fixas), **Matriz de Jaccard 17×17**, análises complementares e **Interpretação Abdutiva**;
    - Histórico completo de decisões com **reversão em 1 clique**;
    - Central de Exportação (**Figuras 300 DPI, Gephi GEXF/GraphML, Parquet, OpenRefine, Relatórios MD/PDF/DOCX**).

23. **Qual é sua funcionalidade mais importante?**  
    A **integração auditável entre curadoria humana reversível (Silver) e geração determinística de redes longitudinais comparáveis (Gold)** — garantindo que cada nó, aresta e métrica de rede possa ser rastreado de volta até o arquivo original.

24. **Existe uma funcionalidade que representa seu principal diferencial?**  
    Um tripé raro em ferramentas científicas:
    1. **Reversibilidade integral e trilha epistêmica** (nenhuma edição apaga o original; toda decisão gera log reversível com justificativa e responsável);
    2. **Auditoria de ponta a ponta** (do `SHA-256` da planilha ao confronto ao vivo com `/issue/archive` do portal OJS e resolução de conflitos ORCID/ROR em cache);
    3. **Governança rigorosa de IA e estatística** (IA nunca altera o corpus canônico; separação estrutural entre evidências, hipóteses e concorrentes).

25. **Quais problemas o usuário consegue resolver por meio dele?**  
    Detectar inconsistências de coleta, conferir se faltam fascículos no corpus em relação ao portal da revista, padronizar instituições/termos sem perder originais, resolver conflitos críticos de ORCID, desambiguar autores com segurança, testar sensibilidade de recortes (17 vs 6 periódicos; com/sem ORCID), confrontar circulação observada contra o acaso (modelo nulo) e exportar figuras/redes prontas para artigo científico e Gephi.

26. **O que o usuário fazia antes de ter acesso à ferramenta?**  
    Trabalhava com dezenas de planilhas Excel/Google Sheets desconectadas, limpezas manuais difíceis de reproduzir, trocas manuais entre Excel → OpenRefine → scripts Python avulsos → Gephi, sem memória centralizada das decisões tomadas pelos colegas do grupo.

27. **Quais tarefas são realizadas com maior frequência?**  
    Explorar registros e confrontar com o portal do periódico (Tela 3), revisar clusters de instituições e palavras-chave variante a variante (Tela 11), adjudicar candidatos de autores e seções fronteiriças (Telas 4 e 11), checar indicadores de qualidade (Tela 1) e inspecionar redes/matrizes (Tela 8).

28. **Quais tarefas são mais complexas?**  
    Desambiguação multi-evidência de autores homônimos sem ORCID (Tela 4), resolução de divergências metodológicas e análise de sensibilidade/modelo nulo (Telas 2, 7 e 8) e curadoria de grandes blocos de variantes institucionais/terminológicas preservando a integridade semântica (Tela 11).

29. **Quais funcionalidades envolvem maior responsabilidade ou risco?**  
    - **Fusão de autores (Tela 4):** erro gera falsas circulações entre periódicos;
    - **Exclusão/inelegibilidade em lote de seções editoriais (Tela 11):** altera o denominador de todo o corpus;
    - **Fusão em lote de instituições/termos (Tela 11):** erro distorce endogenia e redes temáticas;
    - **Resolução de conflitos de ORCID (`VAL-008`):** atribuir ORCID ao autor errado contamina todas as suas obras;
    - **Reversão de decisões (Tela 9) e recálculo Gold (Tela 7):** impactam diretamente os números finais do artigo científico.

30. **Quais novos módulos poderão ser incorporados futuramente?**  
    Busca de ORCID por nome com triangulação automática (ORCID Search + OpenAlex Authors), conector Wikidata para instituições brasileiras, múltiplos projetos/workspaces isolados por disciplina, controle de papéis (revisor vs coordenador), assistente semântico opcional em nuvem (mantendo modo somente sugestão) e importador direto via OAI-PMH.

---

## Bloco 04 — Público-alvo

31. **Quem é o usuário ideal?**  
    Pesquisador de pós-graduação (mestrado/doutorado) ou docente em Ciência da Informação, Biblioteconomia, Cientometria ou Ciências Sociais Aplicadas que precisa de **rigor de engenharia de dados sem ter que programar cada etapa na mão**.

32. **Qual é seu perfil profissional?**  
    Mestrandos, doutorandos, bibliotecários, arquivistas, cientistas da informação, professores universitários e analistas de produção científica.

33. **Qual é seu nível de conhecimento técnico?**  
    **Alto em metodologia científica, bibliometria e organização da informação**, mas **baixo a intermediário em programação, SQL e infraestrutura de software**.

34. **Qual é sua familiaridade com ferramentas digitais?**  
    Acostumado a Excel/Google Sheets, portais OJS, Google Drive, Zotero/Mendeley, eventualmente OpenRefine e Gephi — mas não necessariamente confortável com terminal, Git ou código.

35. **Quais são suas principais necessidades?**  
    Clareza visual sobre o estado real dos dados, confiança de que nada foi corrompido, facilidade para conferir a fonte original (OJS/DOI/ORCID) em 1 clique, trabalho colaborativo sincronizado com o grupo e exportação limpa para artigo científico.

36. **Quais são suas frustrações?**  
    Perder horas consolidando planilhas que não conversam entre si; medo de "estragar" uma base ao fazer uma limpeza em lote; interfaces genéricas que escondem o dado original ou misturam números faltantes com zeros; ferramentas lentas ou cheias de jargão puramente de TI.

37. **Quais são seus receios em relação ao produto?**  
    Cometer uma fusão errada irreversível; não entender de onde saiu um indicador calculado pelo sistema; perder o trabalho colaborativo do grupo; ou ter uma ferramenta "caixa-preta" que não consiga defender perante a banca/revisores de um periódico científico.

38. **O usuário precisa ser treinado para utilizar a ferramenta?**  
    O ideal é que exija **treinamento mínimo**: a própria interface deve guiar o pesquisador pelas **4 fases naturais da pesquisa** (Corpus/Auditoria → Curadoria → Redes/Análise → Governança/Exportação), com microcopy didática, tooltips metodológicos e confirmações claras.

39. **Ele valoriza mais velocidade, simplicidade, precisão ou profundidade?**  
    Em ordem de prioridade: **1º Precisão e auditabilidade**, **2º Profundidade analítica**, **3º Clareza/simplicidade cognitiva** (organização que reduz sobrecarga) e **4º Velocidade** (ganho de escala em lote sem perder o controle).

40. **Existem diferentes perfis de usuários com necessidades distintas?**  
    Sim, 3 perfis complementares:
    - **Pesquisador-Curador:** atua diariamente nas Telas 3, 4, 5, 6 e 11 limpando, conferindo portais e validando variantes;
    - **Pesquisador-Analista / Coordenador:** configura periodizações, sensibilidade, modelo nulo, interpreta redes e revisa divergências/reversões (Telas 1, 2, 7, 8, 9 e 10);
    - **Avaliador / Leitor de Auditoria (futuro/banca):** inspeciona qualidade, histórico de decisões e relatórios de reprodutibilidade (Telas 1, 8, 9 e 10).

---

## Bloco 05 — Contexto de utilização

41. **Onde o webapp será utilizado?**  
    Em ambientes acadêmicos e profissionais de pesquisa: universidades, bibliotecas, escritórios domésticos (*home office*) e ambientes corporativos de estudo.

42. **Em escritórios, residências, ambientes operacionais ou em campo?**  
    Predominantemente em **escritórios e residências** (estações de trabalho de estudo e pesquisa). Não é uma ferramenta de uso em campo.

43. **Será utilizado predominantemente em desktop, tablet ou smartphone?**  
    **95%+ em desktop / notebook** (telas largas `1366px` a `2560px`), pois exige leitura de tabelas densas, comparação lado a lado e análise de grafos e matrizes 17×17. Em tablet/mobile, basta degradação limpa para consulta rápida de dashboards e relatórios.

44. **O usuário acessará o produto diariamente ou eventualmente?**  
    **Diariamente ou várias vezes por semana** durante as fases intensivas de curadoria e redação do trabalho (Blocos III a VI), e **eventualmente** em revisões futuras ou auditorias de manuscrito.

45. **Qual será a duração média de uma sessão?**  
    **Sessões longas e concentradas: 45 minutos a 3 horas contínuas** — o que torna **conforto visual, baixa fadiga ocular, hierarquia tipográfica impecável e preservação de estado/contexto** requisitos críticos de design.

46. **Será utilizado em ambientes com múltiplos monitores?**  
    Sim, frequentemente (ex.: ScientiaGraph em um monitor e o portal OJS/ORCID/manuscrito Word aberto no segundo monitor). Por isso, botões que abrem fontes externas em nova aba e layouts responsivos para janelas divididas (*split screen*) são muito valiosos.

47. **Existe necessidade de utilização noturna?**  
    Sim — pós-graduandos frequentemente trabalham à noite. O **Light Mode editorial** deve ser o padrão principal (excelente para leitura de tabelas extensas e fidelidade às figuras de publicação), com um **Dark Mode opcional suave** (baixo contraste agressivo, sem neon) muito bem-vindo.

48. **O ambiente de trabalho possui restrições tecnológicas?**  
    **Sim — comprovadas empiricamente neste projeto:** máquinas Windows corporativas/institucionais com bloqueio de execução de scripts PowerShell, bloqueio de DLLs por Controle de Aplicativos e firewalls que bloqueiam portas TCP diretas de banco (`5432`/`6543`), permitindo apenas tráfego web HTTPS (`443`). Por isso, **um webapp acessível 100% pelo navegador via HTTPS é essencial**.

49. **O usuário estará submetido a pressão, urgência ou sobrecarga informacional?**  
    **Alta sobrecarga informacional** (milhares de registros, centenas de clusters, 17 periódicos, 14 regras de validação, matrizes 17×17) combinada a **prazos acadêmicos rígidos** (entregas de blocos e bancas). O design precisa **reduzir ruído cognitivo**, nunca amplificá-lo.

50. **Quais consequências podem decorrer de uma interpretação equivocada da interface?**  
    **Consequências epistêmicas e científicas graves:**
    - Confundir **"Ausente na fonte"** com **"Zero"** ou **"Não existe"** produz conclusões falsas (ex.: acusar um periódico de 0% de endogenia quando ele apenas não publicou afiliações);
    - Confundir **"Sugestão de IA / API externa"** com **"Dado confirmado"** compromete a integridade acadêmica;
    - Aprovar uma **fusão em lote** sem perceber falsos positivos escondidos no cluster corrompe a rede de circulação;
    - Comparar duas redes direcionadas sem perceber mudança de filtro/esquema temporal invalida a leitura longitudinal.  
    Logo, a interface deve usar **sinalização visual inequívoca** separando dado observado, normalizado, ausente, sugerido e aprovado.

---

## Bloco 06 — Posicionamento estratégico

51. **Como você deseja que o produto seja percebido?**  
    Como uma **ferramenta científica de alta precisão, confiável, transparente e contemporânea** — o padrão-ouro de rigor metodológico para curadoria e análise de redes do conhecimento.

52. **Ele deve ser percebido como popular, premium ou especializado?**  
    **Especializado** (instrumento de precisão para pesquisa séria), com acabamento visual de nível **premium editorial** — nunca genérico nem amador/improvisado.

53. **Deve transmitir inovação ou tradição?**  
    **Equilíbrio intencional: rigor clássico da tradição científica + clareza da engenharia moderna.** Tradição no método, na documentação e na sobriedade editorial; inovação na automação transparente, nas visualizações interativas e na colaboração em nuvem.

54. **Deve parecer institucional ou comercial?**  
    **Científico-institucional contemporâneo** (como grandes iniciativas de Ciência Aberta — *ORCID*, *Crossref*, *OpenAlex*, *Observable* ou *Nature Portfolio* — e não como um SaaS comercial agressivo de vendas/marketing).

55. **A marca deve transmitir proximidade ou autoridade?**  
    **Autoridade acessível (competente e clara):** transmite firmeza técnica e confiabilidade sem parecer hermética, arrogante ou burocrática.

56. **Deve parecer simples ou sofisticada?**  
    **Sofisticação silenciosa traduzida em clareza:** profunda e poderosa por baixo, mas limpa, respirável e descomplicada na superfície (complexidade progressiva — revelar detalhes técnicos em *drawers*/acordeões quando o pesquisador pedir).

57. **Deve transmitir exclusividade ou acessibilidade?**  
    **Acessibilidade intelectual e Ciência Aberta:** especializada no domínio, mas desenhada para ser compreensível, transparente e acolhedora para pesquisadores de diferentes níveis técnicos.

58. **Qual espaço você deseja ocupar no mercado?**  
    O espaço ainda pouco ocupado entre **planilhas/OpenRefine** (bons em limpeza, sem visão de redes) e **Gephi/VOSviewer** (bons em grafos, sem governança de curadoria nem auditoria de fonte): ser a **bancada completa de curadoria auditável + análise longitudinal de redes científicas**.

59. **O que justificaria alguém escolher sua solução?**  
    Porque é a única que une **auditoria direta da fonte (Bronze + OJS/OAI)**, **curadoria humana em lote 100% reversível**, **análise de redes com modelo nulo e sensibilidade** e **relatórios prontos para defesa científica**, sem jamais agir como caixa-preta.

60. **O que você não gostaria que fosse associado à marca?**  
    - "Caixa-preta de IA" ou promessa exagerada de automação mágica;
    - Aparência de software corporativo frio/antiquado (anos 2000) ou de startup genérica "cyber/neon/futurista";
    - Informalidade excessiva, visual lúdico/infantilizado ou poluição visual estilo "painel de ações da bolsa".

---

## Bloco 07 — Personalidade da marca

61. **Se a marca fosse uma pessoa, como seria?**  
    Uma **cientista de dados / bibliotecária-pesquisadora sênior**: mente analítica afiada, extremamente organizada, metódica, calma sob grande volume de informação, transparente ao explicar cada conclusão e sempre pronta a mostrar as provas e fontes.

62. **Como ela se vestiria?**  
    Estilo **minimalista contemporâneo de alfaiataria leve**: linhas limpas, tecidos de boa qualidade, paleta neutra e sóbria (off-white, azul-marinho profundo, cinza-ardósia) com um único detalhe bem escolhido (um toque de verde-petróleo/teal). Zero ostentação, caimento impecável.

63. **Como se comunicaria?**  
    Com **clareza cristalina, precisão terminológica e honestidade intelectual**: frases objetivas, distingue fatos observados de hipóteses, nunca omite limitações ou ressalvas e usa linguagem que orienta sem infantilizar.

64. **Seria mais reservada ou expansiva?**  
    **Reservada e serena**, porém articulada e solícita quando consultada. Deixa os dados e as evidências brilharem, sem chamar atenção desnecessária para si.

65. **Seria mais formal ou informal?**  
    **Semiformal acadêmico contemporâneo:** respeitosa, precisa e culta, mas sem o peso empolado do juridiquês ou do burocratês.

66. **Seria mais racional ou emocional?**  
    **Predominantemente racional e baseada em evidências** (80% racional / 20% empática no cuidado com o conforto cognitivo e a tranquilidade de quem pesquisa).

67. **Seria mais técnica ou didática?**  
    **Tecnicamente rigorosa com vocação didática:** mantém a precisão dos conceitos (ORCID ISO 7064, Jaccard, modelo nulo, Bronze/Silver/Gold), mas organiza a jornada em passos compreensíveis e explica o "porquê" de cada alerta.

68. **Seria mais conservadora ou disruptiva?**  
    **Evolutiva e criteriosa** (nem conservadora rígida nem disruptiva inconsequente): respeita os cânones do método científico, mas moderniza radicalmente a ergonomia e a engenharia do trabalho de pesquisa.

69. **Quais cinco adjetivos deveriam definir sua personalidade?**  
    1. **Precisa**  
    2. **Transparente**  
    3. **Confiável**  
    4. **Rigorosa**  
    5. **Clara**

70. **Quais cinco adjetivos jamais deveriam defini-la?**  
    1. **Opaca** *(caixa-preta)*  
    2. **Improvisada** *(amadora)*  
    3. **Exagerada** *(hype / espalhafatosa)*  
    4. **Confusa** *(poluída)*  
    5. **Arbitrária** *(irreversível / silenciosa)*

---

## Diferenciais Semânticos (Escala de 1 a 7)

| Extremo A (1) | Posição | Extremo B (7) | Justificativa estratégica |
|---|:---:|---|---|
| Tradicional | **5** | Inovadora | Rigor do método científico clássico com engenharia e ergonomia contemporâneas. |
| Informal | **5** | Formal | Semiformal acadêmico contemporâneo: sóbrio e preciso, sem burocratês. |
| Minimalista | **2** | Expressiva | Minimalismo funcional: a interface sai de cena para os dados e grafos protagonizarem. |
| Popular | **5** | Exclusiva | Especializada e criteriosa (não massificada), mas aberta à Ciência Aberta (não elitista). |
| Humana | **5** | Tecnológica | Engenharia forte de dados/redes, mas com curadoria humana no centro das decisões. |
| Conservadora | **4** | Disruptiva | Evolutiva e confiável: moderniza o fluxo sem parecer experimento instável. |
| Amigável | **3** | Imponente | Acessível e acolhedora para longas sessões, mantendo autoridade intelectual. |
| Orgânica | **6** | Geométrica | Precisão estrutural de grafos, nós, matrizes e grades editoriais. |
| Discreta | **2** | Impactante | Sofisticação silenciosa; o impacto vem da clareza e dos achados, não de efeitos visuais. |
| Lúdica | **6** | Séria | Instrumento científico de alta responsabilidade epistêmica. |
| Leve | **5** | Robusta | Sensação de solidez e integridade estrutural, sem pesar visualmente. |
| Experimental | **6** | Consolidada | Precisa transmitir maturidade, confiabilidade e estabilidade para defesa acadêmica. |
| Generalista | **7** | Especializada | Feita sob medida para curadoria bibliográfica e análise de redes científicas. |
| Emocional | **7** | Analítica | Orientada a evidências, rastreabilidade, estatística e transparência metodológica. |
| Convencional | **5** | Autoral | Linguagem visual própria e memorável dentro da gramática reconhecida da ciência de dados. |

---

## Bloco 08 — Emoções e percepção

71. **O que o usuário deve sentir ao acessar o produto pela primeira vez?**  
    **Alívio cognitivo, clareza imediata e confiança técnica** — a sensação de estar diante de um laboratório organizado, não de um amontoado de planilhas.

72. **O que deve sentir após utilizá-lo?**  
    **Domínio pleno sobre seus dados**, tranquilidade por saber que cada escolha está registrada e pode ser revertida, e segurança para defender os resultados em artigo ou banca.

73. **A marca deve transmitir segurança?**  
    **Sim, prioridade absoluta.** Segurança de dados, integridade metodológica e proteção contra erros irreversíveis.

74. **Deve transmitir poder?**  
    **Poder analítico silencioso** (capacidade de lidar com milhares de registros e redes complexas), nunca poder agressivo ou intimidador.

75. **Deve transmitir controle?**  
    **Sim, fortemente.** O pesquisador deve sentir que está no comando de cada filtro, fusão, exceção e recálculo.

76. **Deve transmitir inteligência?**  
    **Sim — inteligência rigorosa e transparente**, não "mágica" ou exibicionista.

77. **Deve transmitir precisão?**  
    **Sim, é o atributo central da marca** (exatidão de números, alinhamento tabular, semântica inequívoca de estados).

78. **Deve transmitir simplicidade?**  
    **Clareza estrutural (simplicidade organizada)** — reduzir atrito sem empobrecer a profundidade científica.

79. **Deve despertar curiosidade?**  
    **Sim, curiosidade investigativa:** vontade de explorar padrões nas redes, comparar períodos e testar hipóteses concorrentes.

80. **Quais emoções devem ser evitadas?**  
    Ansiedade (medo de clicar e estragar dados), sobrecarga/desorientação, desconfiança (não saber de onde veio um número) e tédio visual por excesso de monotonia cinza mal hierarquizada.

---

## Bloco 09 — Concorrência e referências

81. **Quais são seus concorrentes diretos?**  
    Não há um único concorrente direto que cubra todo o ciclo; o espaço é disputado por combinações de **VOSviewer**, **CiteSpace**, **Bibliometrix / Biblioshiny**, **SciMAT**, **Cortext Manager** e **Gephi**.

82. **Quais são seus concorrentes indiretos?**  
    Fluxos manuais com **Excel / Google Sheets + OpenRefine + scripts Python/R avulsos + Zotero + Gephi**, além de plataformas comerciais de inteligência científica como **Scopus / SciVal**, **Web of Science / InCites**, **Dimensions** e **OpenAlex**.

83. **Quais produtos possuem identidade visual que você admira?**  
    **Linear**, **Observable**, **OpenAlex**, **Stripe Docs**, **Notion**, **Crossref / ORCID** e editorias de visualização de dados como **The Economist / Our World in Data / Nature Portfolio**.

84. **O que exatamente você admira nessas identidades?**  
    - *Linear / Stripe Docs:* precisão tipográfica, bordas finas (`1px`), hierarquia cristalina e uso exemplar de fonte monoespaçada para IDs/metadados.
    - *Our World in Data / Nature / Observable:* seriedade editorial, legibilidade em gráficos/matrizes densas e respeito absoluto aos dados.
    - *OpenAlex / ORCID / Crossref:* credibilidade de Ciência Aberta sem parecer burocracia governamental datada.

85. **Quais produtos possuem interfaces que considera excelentes?**  
    **Linear** (velocidade, organização de filas e estados), **Observable** (exploração interativa de dados), **Supabase Studio** (tabelas densas bem resolvidas) e **GitHub** (clareza em histórico, diffs e rastreabilidade).

86. **Quais marcas você considera visualmente inadequadas?**  
    Interfaces acadêmicas legadas tipo OJS 2 / portais universitários desatualizados (poluídos e sem hierarquia) e ferramentas científicas desktop antigas (ex.: interfaces Java/Swing cheias de botões microscópicos sem respiro, como Gephi/CiteSpace/VOSviewer padrão).

87. **O que considera saturado visualmente em seu segmento?**  
    Gradientes roxo-azul "AI neon" em fundo preto, ícones de cérebro/robô brilhante para IA, redes genéricas de pontinhos luminosos em 3D (*stock art* de "big data") e cores primárias berrantes em gráficos.

88. **Existem padrões de mercado dos quais deseja se afastar?**  
    Sim: estética "crypto/cyberpunk/AI hype", dashboards cheios de medidores decorativos (*gauges* inúteis) e temas excessivamente escuros que prejudicam a leitura prolongada de tabelas bibliográficas.

89. **Existem marcas de outros segmentos que poderiam servir de inspiração?**  
    **Cartografia científica e design editorial suíço** (grides rigorosos, sinalização clara), **Financial Times / Bloomberg** (densidade legível sem caos, especialmente o editorial sóbrio do FT), e **ferramentas de precisão** como *Figma* e *Raycast* na organização de comandos e painéis.

90. **Você prefere seguir uma linguagem reconhecida pelo mercado ou construir uma linguagem própria?**  
    **Híbrido inteligente:** adotar convenções reconhecíveis de UX/UI para ferramentas analíticas (evitando curva de aprendizado desnecessária), mas com uma **assinatura visual própria de rigor editorial-científico**.

---

## Bloco 10 — Preferências estéticas

91. **Existem cores que considera adequadas?**  
    - Base neutra editorial: **Off-white** (`#F8FAFC`), **Branco puro** (`#FFFFFF`), **Cinza-ardósia** (`#1E293B` texto, `#64748B` secundário, `#E2E8F0` bordas).
    - Primária institucional: **Azul-marinho acadêmico profundo** (`#1F4E78` / `#1B365D`).
    - Acento analítico: **Teal / Verde-petróleo científico** (`#0D9488`).
    - Paleta semântica controlada: Esmeralda (`#15803D`), Âmbar (`#B45309`), Carmesim sóbrio (`#B91C1C`), Índigo suave (para marcação de sugestões de IA/APIs).

92. **Existem cores que devem ser evitadas?**  
    Roxo/magenta neon ("clichê de IA"), verde-limão fosforescente, amarelo vivo sobre fundo branco, vermelho puro berrante (`#FF0000`) e laranja promocional agressivo.

93. **Prefere cores vibrantes ou dessaturadas?**  
    **Dessaturadas e sóbrias** nas superfícies e estrutura; **saturação controlada e seletiva** apenas onde há significado analítico (escalas de calor, fluxos de destaque e badges de alerta).

94. **Prefere contrastes intensos ou suaves?**  
    **Contraste alto na tipografia (legibilidade WCAG AA/AAA)** e **contraste suave nas divisões estruturais** (bordas sutis e elevações leves entre cartões).

95. **Prefere interfaces claras ou escuras?**  
    **Clara (Light Mode) como padrão principal** — essencial para tabelas bibliográficas longas e coerência com relatórios/figuras 300 DPI — com **Dark Mode opcional suave** para uso noturno.

96. **Prefere formas geométricas ou orgânicas?**  
    **Geométricas** (nós, arestas, matrizes, grades modulares), com suavidade sutil para não ficar rígido demais.

97. **Prefere cantos arredondados ou retos?**  
    **Levemente arredondados (`6px` a `10px` em cards, `4px` a `6px` em botões/badges)** — transmite precisão técnica contemporânea sem a aspereza de cantos `0px` nem a informalidade de `24px` (*pill*).

98. **Prefere superfícies planas ou com profundidade?**  
    **Predominantemente planas com bordas finas (`1px`)** e profundidade muito sutil apenas em modais, *drawers* e *popovers* para sinalizar hierarquia de foco.

99. **Prefere composições simétricas ou assimétricas?**  
    **Grides estruturados e equilibrados** (simetria em dashboards/cards e assimetria funcional controlada em layouts mestre-detalhe, como lista de candidatos à esquerda + painel de evidências à direita).

100. **Prefere elementos visuais discretos ou marcantes?**  
     **Discretos na moldura, marcantes nos dados** (os gráficos, grafos e alertas reais devem se destacar naturalmente).

101. **Existe preferência por gradientes?**  
     **Evitar gradientes decorativos na UI.** Permitir gradientes apenas onde representam **escala quantitativa contínua** (ex.: barra de cor perceptual *Viridis* / *Teal-Navy* da Matriz de Jaccard 17×17).

102. **Existe preferência por algum estilo tipográfico?**  
     - **Sans-serif geométrica/neo-grotesca limpa** para UI e leitura (`Inter`, `Plus Jakarta Sans` ou `IBM Plex Sans`);
     - **Monoespaçada de alta legibilidade** para códigos, IDs estáveis (`ART-`, `AUT-`, `DEC-`), ORCIDs, DOIs, hashes `SHA-256` e métricas tabulares (`JetBrains Mono` ou `IBM Plex Mono`, com `tabular-nums`);
     - Opcionalmente, uma **serifada editorial discreta** apenas em capas de relatórios PDF/DOCX ou títulos editoriais de destaque.

103. **Qual é sua percepção sobre animações?**  
     **Funcionais, rápidas (`150–220ms`) e contidas:** transições suaves em acordeões, *drawers*, feedback de salvamento/reversão e carregamento de consultas externas; jamais animações espalhafatosas que atrasem o fluxo de curadoria.

104. **Prefere ilustrações ou fotografias?**  
     **Nenhuma fotografia genérica.** Usar **diagramas vetoriais minimalistas, iconografia linear consistente (`Lucide`) e visualizações de dados reais**.

105. **Existe algum estilo visual que deseja evitar expressamente?**  
     Glassmorphism exagerado, neumorfismo, estética cyberpunk/neon de IA, *flat design* infantilizado com ilustrações estilo "corporativo alegre" (*Corporate Memphis*) e interfaces superlotadas sem respiro.

---

## Bloco 11 — Logotipo, símbolo e naming

106. **A marca deve possuir um símbolo independente?**  
     **Sim.** Um símbolo compacto e memorável (que funcione perfeitamente em `16×16` favicon, barra lateral colapsada, selo de relatórios PDF/DOCX e avatar do GitHub).

107. **Existe algum conceito que deveria ser representado graficamente?**  
     A interseção entre **conhecimento/registro científico** (camadas, documento, grade) e **rede direcionada/circulação** (nós conectados por trajetórias vetoriais e precisão geométrica).

108. **Existe alguma metáfora visual associada ao produto?**  
     - Um **grafo geométrico de precisão** (nós de tamanhos distintos conectados por fluxos limpos formando sutilmente um `S`, um `G` ou um polígono/constelação estruturada);
     - Ou a sobreposição limpa das **3 camadas (Bronze/Silver/Gold)** convergindo para um **nó relacional**.

109. **Prefere símbolos abstratos ou figurativos?**  
     **Geométrico-abstrato com alusão clara a grafos/conexões** (nunca literal/clichê como lupa, beca de formatura, tubo de ensaio ou cérebro).

110. **O nome deve ser o protagonista da identidade?**  
     **Equilíbrio entre símbolo + wordmark (`ScientiaGraph`)**: no cabeçalho completo e nos documentos oficiais, o conjunto *símbolo + tipografia* divide o protagonismo (com diferenciação sutil de peso entre **Scientia** e **Graph**, por exemplo); em espaços reduzidos, o símbolo opera sozinho.

111. **Existem símbolos culturalmente relevantes?**  
     A estética da **cartografia do conhecimento**, **diagramas científicos clássicos** e **redes nodais** — universalmente reconhecíveis na comunidade científica internacional.

112. **Existem símbolos que não podem ser utilizados?**  
     Clichês de IA (cérebros elétricos, estrelinhas *sparkles* genéricas como marca principal, robôs), brasões universitários oficiais sem autorização, e ícones genéricos de "nuvem" ou "engrenagem".

113. **A marca deve fazer referência explícita ao seu segmento?**  
     De forma **elegante e sutil** (via geometria de grafo/rede e sobriedade editorial), sem cair no óbvio literal de "lupa + livro".

114. **O logotipo precisa conviver com marcas institucionais?**  
     **Sim.** Frequentemente aparecerá ao lado das identidades da **UFES**, **PPGCI/UFES**, eventualmente **CAPES/CNPq**, **OpenRefine**, **Gephi**, **ORCID** e **ROR** (em apresentações, relatórios PDF/DOCX e artigos). Portanto, precisa de versão **monocromática/negativa limpa** e área de respiro bem definida.

115. **Há necessidade de criar submarcas para diferentes produtos ou módulos?**  
     Não submarcas independentes, mas um **sistema coeso de rótulos de módulos/camadas** (ex.: `ScientiaGraph · Studio`, `ScientiaGraph · Gold`, ou badges das camadas *Bronze / Silver / Gold* e das 4 Fases).

---

## Bloco 12 — Direção de interface

116. **A interface deve priorizar velocidade ou exploração?**  
     **Equilíbrio contextual por fase:**
     - *Exploração reflexiva* nas Telas 1, 3 e 8 (dashboard, registros, redes e interpretação abdutiva);
     - *Produtividade e velocidade segura* nas Telas 4, 5, 6 e 11 (filas de curadoria e clustering em lote).

117. **Deve possuir alta ou baixa densidade informacional?**  
     **Densidade média-alta bem respirada (estilo editorial-analítico):** exibir dados suficientes para comparar evidências sem precisar abrir 10 janelas, mas com generosa hierarquia visual, alinhamento tabular e detalhamento progressivo (*expanders/drawers*).

118. **A navegação deve ser permanentemente visível?**  
     **Sim, via Sidebar esquerda colapsável** agrupada nas **4 Fases Científicas** (permitindo recolher para ícones quando o usuário precisar de largura total em tabelas 17×17 ou grafos).

119. **O usuário precisa acessar múltiplos módulos simultaneamente?**  
     Em geral trabalha em uma tela principal por vez, mas frequentemente precisa **confrontar dados de referência** (ex.: abrir detalhes de um artigo/fascículo em *drawer* lateral, ou abrir o portal OJS/ORCID em nova aba sem perder a posição na tabela).

120. **Deve ser possível personalizar a disposição dos painéis?**  
     Não é necessário *drag-and-drop* complexo de widgets. Basta oferecer **sidebar colapsável, largura ajustável em split-views e controle de visibilidade de colunas** em tabelas grandes.

121. **O produto terá dashboards?**  
     **Sim** — Tela 1 (Dashboard de Qualidade do Corpus) e cards-resumo analíticos nas Telas 2, 4, 8 e 11.

122. **Haverá tabelas com grandes volumes de dados?**  
     **Sim, intensamente** (7.207 artigos, 17.320 autorias, 47.375 palavras-chave, 3.462 achados, 6.658 candidatos, centenas de clusters). Exigem paginação limpa, busca rápida, filtros combinados, colunas fixas, `tabular-nums` e **linhas expansíveis (Accordion)** na Tela 11.

123. **Haverá visualização de documentos?**  
     **Sim:** pré-visualização de relatórios Markdown (Relatório de Reprodutibilidade, Quadro Abdutivo), visualização estruturada de payloads JSON brutos (Bronze) e links diretos para artigos/volumes nos portais OJS.

124. **Haverá grafos, mapas ou diagramas?**  
     **Sim — elemento central:** **4 Redes Direcionadas de Movimentação** com coordenadas fixas `(x, y)` e escalas comparáveis (com alternância entre *visão individual* e *painel 2×2 comparativo*), **Matriz de Calor Jaccard 17×17**, gráficos de barras de cobertura e gráficos de `z-score` do modelo nulo.

125. **Haverá assistentes de inteligência artificial?**  
     **Sim, em caráter estritamente auxiliar/somente leitura** (Ollama local ou futuro conector opcional): sugestões aparecem sempre em card/badge visualmente distinto, nunca executam alterações sozinhas.

126. **Haverá colaboração entre usuários?**  
     **Sim.** Múltiplos pesquisadores do grupo acessam o mesmo banco PostgreSQL/Supabase simultaneamente; cada usuário se identifica no login e o nome do **Revisor ativo** fica visível na TopBar e carimbado em cada decisão.

127. **Haverá operações críticas ou irreversíveis?**  
     Há **operações críticas de alto impacto científico** (fusões em lote de instituições/termos, fusão de autores, marcação de inelegibilidade em lote, resolução de `VAL-008`, recálculo Gold), mas **arquiteturalmente TODAS são reversíveis** via Tela 9. Ainda assim, exigem **modal/formulário explícito de confirmação com justificativa obrigatória**.

128. **Será necessário trabalhar com múltiplos estados de aprovação?**  
     **Sim:** `pendente`, `em_revisao`, `aprovado`, `rejeitado`, `adiado`, `revertido`, além de status editoriais (`elegivel`, `revisao_humana`, `inelegivel`) e status de divergências (`aberta`, `configuravel_em_sistema`, `decidida_pesquisador`).

129. **A interface deve permitir diferentes níveis de detalhamento?**  
     **Sim (revelação progressiva em 3 níveis):** Visão Macro (KPIs e gráficos por periódico) → Visão Intermediária (tabelas filtráveis e clusters) → Visão Micro/Forense (comparação Original × Normalizado × 6 campos Bloco II × Payload JSON Bronze + link OJS/DOI).

130. **O usuário precisa exportar informações ou relatórios?**  
     **Sim, constantemente:** PNG 300 DPI, pacotes Gephi (`.zip` com GEXF 1.2 / GraphML / CSV), CSV/Parquet, CSVs OpenRefine, XLSX de revisão humana, JSON de histórico reproduzível e relatórios em **Markdown, PDF A4 e Word (`.docx`)**.

---

## Bloco 13 — Semântica visual dos dados

131. **Quais tipos de informação serão apresentados?**  
     Metadados bibliográficos (títulos, DOIs, anos, seções), identidades (autores, ORCIDs, instituições, RORs), indicadores percentuais de cobertura, regras de validação, escores de similaridade (`0.0–1.0` / `0–100%`), redes direcionadas ponderadas, matrizes de similaridade, estatísticas inferenciais (`z-score`, `p-valor`, `Spearman ρ`), logs JSON e argumentos abdutivos textuais.

132. **Existem categorias que precisam ser visualmente diferenciadas?**  
     **Sim — diferenciação epistêmica obrigatória:**
     - **Camadas:** *Bronze* (âmbar-terroso/bronze discreto), *Silver* (ardósia/prata), *Gold* (dourado sóbrio/azul-marinho).
     - **Natureza do dado:** *Observado (`_original`)*, *Normalizado (`_normalizado`)*, *Sugerido/Inferido (IA ou API)*, *Derivado (`Gold`)* e *Ausente na fonte*.

133. **Existe hierarquia entre os dados?**  
     Sim: **Corpus (17 periódicos) → Periódico → Fascículo/Edição → Artigo → Ocorrência de Autoria → Afiliações Institucionais (N:N) / Palavras-chave**, paralelo às **Autoridades Canônicas** (Autor, Instituição, Termo, Categoria).

134. **Existem informações que demandam atenção imediata?**  
     Sim: **Erros críticos abertos** (especialmente `VAL-008` — conflito de ORCID), **Alertas de viés de cobertura institucional `< 50%`** (ex.: *Em Questão*), **Fascículos `somente_no_portal`** na auditoria OJS e **Divergências metodológicas abertas (`DIV-M5`, `DIV-M8`)**.

135. **Existem diferentes níveis de risco?**  
     Sim: `erro` (carmesim — exige correção/resolução), `alerta` (âmbar — exige revisão humana ou cautela interpretativa, como `VAL-011`/`VAL-012`/`VAL-014`) e `info` (azul-cinza neutro — registro informativo, como `VAL-004`).

136. **Existem diferentes graus de certeza?**  
     Sim: **Confirmado por identificador único oficial** (ORCID ISO 7064 / ROR / DOI validado), **Sugerido deterministicamente** (com escore numérico explícito, ex.: `score = 0.87`), **Sugerido por IA/API** (não confirmado) e **Incerto / Pendente**.

137. **É necessário diferenciar fatos de inferências?**  
     **Sim — requisito metodológico central.** Tanto nas fichas de registro (*Observado* vs *Normalizado*) quanto na Tela 8 Aba 4 (*Quadro Abdutivo*: **Evidências empíricas** em bloco visual distinto de **Hipótese explicativa**, **Hipóteses concorrentes** e **Testes complementares**).

138. **É necessário identificar informações produzidas por IA?**  
     **Sim, obrigatoriamente.** Qualquer conteúdo gerado por Ollama/LLM deve exibir badge dedicado (ex.: `Sugestão IA · Somente leitura · Modelo qwen2.5:3b`) e cor/borda distinta das evidências determinísticas.

139. **É necessário identificar informações validadas por humanos?**  
     **Sim.** Exibir selo de validação humana (`Validado por <revisor> em <data> · DEC-xxxx`) distinguindo claramente o que já passou por curadoria do que ainda é automático/pendente.

140. **Existe necessidade de representar a proveniência dos dados?**  
     **Sim.** Os **6 campos obrigatórios do Bloco II** (`fonte`, `fonte_registro`, `data_coleta`, `extracao_metodo`, `status_validacao`, `validado_por`) + `SHA-256` do arquivo Bronze devem ter componente visual dedicado e fácil de inspecionar.

141. **Existem entidades que precisam de iconografia própria?**  
     Sim, um conjunto consistente e minimalista para: **Periódico**, **Fascículo/Volume**, **Artigo**, **Autor**, **ORCID**, **Instituição / ROR**, **Palavra-chave / Tema**, **Camadas Bronze/Silver/Gold**, **Auditoria OJS/OAI**, **Sugestão IA**, **Decisão / Reversão** e **Hipótese Abdutiva**.

142. **Há padrões cromáticos previamente estabelecidos no segmento?**  
     - **ORCID:** verde institucional característico (usável em micro-badge de identificador oficial);
     - **Mapas de calor científicos (Jaccard):** escalas perceptualmente uniformes (*Viridis* ou *YlGnBu / Teal-Navy*), amigáveis a daltonismo, com **diagonal branca/neutra `—`**;
     - **Atenção:** evitar escalas *rainbow/jet* (anti-padrão científico).

143. **Existem informações sigilosas ou classificadas?**  
     Os dados bibliográficos são públicos, mas **credenciais de acesso do grupo, strings de conexão do banco e decisões em andamento** exigem acesso autenticado (`Login Modo B`) e proteção contra vazamento de erros internos na tela.

144. **Existem requisitos de auditoria e rastreabilidade?**  
     **Extremos:** cada decisão exibe seu `decisao_id`, timestamp UTC, autor da ação, justificativa, diff antes/depois, hash `SHA-256` de lotes JSON e `config_hash` das execuções.

145. **Quais interpretações equivocadas a linguagem visual deve impedir?**  
     1. Nunca deixar **"Ausente na fonte"** parecer **zero (`0`)** ou **erro vermelho**;
     2. Nunca deixar **sugestão de IA / API** parecer **verdade canônica confirmada**;
     3. Nunca omitir **avisos de baixa cobertura (`<50%`)** ao lado de indicadores de endogenia;
     4. Nunca esconder **qual esquema temporal e filtro de sensibilidade** (17 vs 6 periódicos; todos vs apenas ORCID) estão ativos ao olhar uma rede ou matriz.

---

## Bloco 14 — Comunicação e tom de voz

146. **Como o produto deve se comunicar com o usuário?**  
     De forma **clara, objetiva, respeitosa e cientificamente transparente** — como um colega metodólogo experiente ajudando a auditar a base.

147. **Deve utilizar linguagem técnica ou acessível?**  
     **Técnica precisa, porém descomplicada:** usa corretamente termos do domínio (*fascículo, autoria, afiliação, Jaccard, modelo nulo, endogenia, reversível*), traduzindo jargões de TI em linguagem compreensível para pesquisadores.

148. **Deve tratar o usuário pelo nome?**  
     **Sim, de forma discreta e funcional** — exibindo o nome do revisor na barra superior (ex.: `Revisor ativo: Eduardo`) e pré-preenchendo automaticamente os formulários de decisão para reforçar a responsabilidade autoral.

149. **Deve utilizar humor?**  
     **Não.** Ambiente de rigor científico exige serenidade e clareza; nada de piadas, emojis excessivos ou mensagens "engraçadinhas" em erros/carregamentos.

150. **Deve empregar terminologia específica do segmento?**  
     **Sim** — seguindo rigorosamente o dicionário de dados do Bloco II (*ocorrência de autoria*, *registro editorial original*, *seção fronteiriça*, *circulação nova*, *interpretação abdutiva*, *viés de cobertura*).

151. **Como deve comunicar erros?**  
     De forma **calma, diagnóstica e acionável**: explicar *o que* aconteceu, *qual dado/portal* foi afetado e *qual ação segura* o usuário pode tomar — sem culpar o usuário e sem expor stacktraces crus ou senhas.

152. **Como deve comunicar advertências?**  
     De forma **informativa e metodológica** (ex.: *"Atenção metodológica: Em Questão possui 27,39% de cobertura de afiliação (<50%). Interprete a endogenia com cautela."*).

153. **Como deve explicar funcionalidades complexas?**  
     Via **microcopy concisa no subtítulo da tela + tooltips contextuais (`?`)** explicando a fórmula ou regra aplicada (ex.: como o Observado ÷ Esperado ou o modelo nulo por permutação funcionam).

154. **Como deve transmitir limitações e incertezas?**  
     Com **total franqueza científica**, integradas ao próprio componente (badges de ressalva, notas metodológicas visíveis ao lado das métricas, separação explícita de ausências).

155. **Como deve comunicar resultados produzidos por inteligência artificial?**  
     Sempre rotulados explicitamente como **"Sugestão auxiliar (não aplicada ao corpus)"**, exibindo modelo, confiança/evidência e exigindo clique consciente de aprovação humana.

---

## Bloco 15 — Restrições técnicas

156. **Qual é a tecnologia utilizada no frontend?**  
     - **Versão atual em produção (`v0.1`):** Python + **Streamlit** (`1.40+`, Plotly, Matplotlib).
     - **Nova fase (`v0.2` — concepção no Google AI Studio):** **React 19 + TypeScript + Vite**, consumindo uma camada fina **FastAPI** sobre o backend Python já consolidado.

157. **Existe uma biblioteca de componentes definida?**  
     Preferência por componentes limpos e auditáveis em **Tailwind CSS** + **shadcn/ui (Radix Primitives)** + **Lucide Icons** + **Recharts** (mais SVG/D3 ou Plotly.js para grafos e matriz Jaccard).

158. **O projeto utiliza Tailwind CSS, Material UI, shadcn/ui ou outra solução?**  
     **Tailwind CSS + shadcn/ui** é a escolha recomendada (máxima leveza, controle tipográfico editorial, fácil manutenção por humanos e agentes de IA, sem peso visual de Material Design genérico).

159. **Existe código previamente desenvolvido?**  
     **Sim:** 100% do backend científico em Python (`42` módulos em `src/scientiagraph/`, `29` tabelas SQLite/PostgreSQL, `35` testes `pytest` passando) e a interface funcional de 11 telas em Streamlit. O novo frontend será acoplado via API REST `/api/v1/...`.

160. **Há componentes que precisam ser preservados?**  
     Os **contratos funcionais e regras epistêmicas de todas as 11 telas**, especialmente:
     - Linhas expansíveis com checkboxes variante a variante na Tela 11;
     - Auditoria ao vivo OJS `/issue/archive` (padrão 10 páginas) e OAI-PMH nas Telas 2 e 3;
     - 4 redes direcionadas com coordenadas fixas `(x, y)` e matriz Jaccard 17×17 com diagonal `—` na Tela 8;
     - Reversão integral de decisões na Tela 9 e exportações 300 DPI / Gephi / PDF / DOCX na Tela 10.

161. **Há limitações de desempenho?**  
     Sim: consultas vão sobre WAN até o Supabase PostgreSQL (latência de rede) e tabelas têm milhares de linhas. Por isso o frontend deve usar **paginação no servidor**, *skeleton loaders*, estados de carregamento claros em chamadas a portais externos (OJS/ROR/ORCID/Crossref) e virtualização quando necessário.

162. **O sistema precisa funcionar offline?**  
     Na **versão local (Modo A — SQLite + Ollama)**, sim — deve funcionar 100% offline/localhost (sem quebrar se a internet estiver ausente, com fontes com fallback local). Na **versão nuvem (Modo B — Supabase)**, opera online via HTTPS.

163. **Existem requisitos de acessibilidade?**  
     Sim: **contraste mínimo WCAG 2.1 AA**, **escalas de cor seguras para daltonismo** em gráficos e mapas de calor (nunca depender apenas de vermelho vs verde — combinar cor + ícone + rótulo textual), navegação por teclado em tabelas/modais e foco visível.

164. **O produto deverá suportar múltiplos temas?**  
     **Light Mode** (principal, obrigatório) + **Dark Mode** (opcional bem-vindo, via CSS variables/tokens semânticos).

165. **Existem restrições para utilização de fontes externas?**  
     Usar apenas **fontes open-source (Google Fonts / SIL OFL)** como `Inter` + `JetBrains Mono`, com opção de empacotamento local (`@fontsource`) e *fallback* de sistema para funcionamento perfeito no Modo A offline.

166. **Existem restrições relacionadas ao licenciamento de ícones?**  
     Somente bibliotecas **open-source permissivas (MIT/ISC)** — **Lucide Icons** é o padrão preferido.

167. **O design deverá ser implementado por desenvolvedores humanos ou agentes de IA?**  
     **Fluxo híbrido assistido por IA:** concepção do design e protótipo de frontend no **Google AI Studio** + integração, engenharia de API e testes automatizados por **agente de IA (Antigravity)** sob validação humana do pesquisador. Por isso, **tokens claros, componentes modulares e regras explícitas** são essenciais.

168. **Existe necessidade de entregar tokens em CSS, JSON ou outro formato?**  
     **Sim!** Entregar **CSS Custom Properties (`tokens.css`) + configuração Tailwind (`tailwind.config`) + arquivo JSON de design tokens** (para manter coerência exata também nos gráficos Matplotlib 300 DPI e nos relatórios PDF/DOCX gerados em Python).

169. **Será necessário suportar white label?**  
     Não nesta fase. No futuro, no máximo a inserção opcional do logotipo da instituição parceira (ex.: UFES/PPGCI) no cabeçalho dos relatórios exportados.

170. **Existem requisitos de segurança que impactam a interface?**  
     **Sim:** tela de login obrigatória no Modo B (nome do revisor + senha do grupo), zero acesso direto do navegador ao Supabase (RLS fechado), zero segredos/chaves de API no bundle frontend, exibição sanitizada de erros e identificação clara do revisor em toda ação de escrita.

---

## Bloco 16 — Aplicações da identidade visual

171. **A marca será utilizada apenas no webapp?**  
     **Não** — será usada em todo o ecossistema científico do projeto (webapp, documentação, figuras de artigo, relatórios e apresentações).

172. **Haverá uma landing page?**  
     Possivelmente uma página institucional/documental simples (ou página de apresentação no GitHub Pages / tela inicial de login enriquecida), mas a prioridade imediata é o **webapp**.

173. **Haverá documentação técnica?**  
     **Sim, já existe** (Documentação Canônica + 8 documentos técnicos + relatórios de Sprints 1 a 6 em Markdown, PDF A4 e Word `.docx`). A identidade visual deve guiar a capa, paleta e tipografia dessa documentação.

174. **Haverá apresentações institucionais?**  
     **Sim** — apresentações de seminários da disciplina (PBL 3 / ARSI), qualificação e defesa de mestrado (PPGCI/UFES) e eventualmente congressos (ENANCIB / EBBC).

175. **Haverá relatórios exportados em PDF?**  
     **Sim, recurso nativo do sistema** (Relatório de Reprodutibilidade, Quadro Abdutivo, Auditoria Prévia, Documentação Canônica — já gerados em PDF A4 e Word `.docx`). A paleta e o símbolo da marca devem funcionar perfeitamente em **impressão A4**.

176. **Haverá materiais comerciais?**  
     Não nesta fase.

177. **Haverá perfis em redes sociais?**  
     Não previstos no curto prazo (apenas repositório GitHub e eventual divulgação acadêmica).

178. **Haverá aplicativo mobile?**  
     Não. Apenas responsividade decente do webapp para consulta eventual em tablet/celular.

179. **Haverá vídeos demonstrativos?**  
     Sim, pode haver gravações de tela / *walkthroughs* para apresentação acadêmica do PBL 3 e demonstração de reprodutibilidade — por isso o webapp precisa ter ótima leitura em gravações `1080p`.

180. **Haverá materiais de treinamento?**  
     Sim — guias rápidos de uso e curadoria para os colegas do grupo PBL 3 (em PDF/DOCX/Markdown).

---

## Bloco 17 — Governança e evolução

181. **Quem será responsável por manter a identidade visual?**  
     O pesquisador idealizador do projeto (com apoio do sistema de design versionado no próprio repositório Git do ScientiaGraph).

182. **Quem terá autoridade para aprovar modificações?**  
     O pesquisador responsável pelo projeto ScientiaGraph (em alinhamento com os demais membros do grupo PBL 3 quando envolver usabilidade).

183. **Diferentes equipes poderão desenvolver novos módulos?**  
     Sim — futuramente outros pesquisadores, colaboradores open-source ou agentes de IA podem acrescentar novos módulos (ex.: novos conectores de API ou novas visualizações Gold).

184. **Existe necessidade de documentação formal dos componentes?**  
     **Sim, em formato leve e objetivo:** um *Design System Spec* (`design-system.md` + `tokens.json`) documentando cores semânticas, tipografia, badges de estado, tabelas, acordeões, modais de decisão e paleta de gráficos.

185. **O sistema de design deverá ser versionado?**  
     **Sim**, diretamente no repositório Git junto com o código e os tokens (`v1.0`, `v1.1`, ...).

186. **Haverá novos produtos associados à marca?**  
     Mais provável a evolução modular dentro do próprio ScientiaGraph (ex.: `ScientiaGraph CLI`, `ScientiaGraph Studio`, `ScientiaGraph Cloud`), todos sob a mesma marca-mãe.

187. **Existe necessidade de personalização por cliente?**  
     Não. Apenas suporte futuro a metadados do projeto ativo (nome da pesquisa/instituição exibido nos cabeçalhos de relatórios exportados).

188. **Quais elementos devem permanecer invariáveis?**  
     Logotipo/símbolo, paleta institucional primária, **semântica visual de estados epistêmicos** (observado vs normalizado vs ausente vs sugestão IA vs validado humano), escalas de cor científicas acessíveis e a estrutura de confirmação auditável.

189. **Quais elementos podem sofrer adaptações?**  
     Layout de novos módulos analíticos, variações de gráficos conforme novos esquemas temporais, adição de novos filtros/facetas e alternância Light/Dark.

190. **Como será controlada a consistência visual ao longo do tempo?**  
     Por meio de **design tokens centralizados (`CSS` + `JSON`)**, biblioteca única de componentes reutilizáveis (`KpiCard`, `StatusBadge`, `DataTable`, `ConfirmDecisionModal`), revisão por checklist de princípios e testes automatizados de regressão.

---

## Bloco 18 — Expectativas e critérios de sucesso

191. **O que faria você considerar o projeto visual um sucesso?**  
     Um sistema com **identidade própria, sóbria e memorável**, onde qualquer pesquisador ou membro de banca olhe para o webapp, para o logotipo e para os relatórios PDF/figuras 300 DPI e reconheça imediatamente **excelência científica, clareza e integridade metodológica** — além de tornar a curadoria diária mais rápida, confortável e sem ambiguidades.

192. **O que faria você considerar o projeto um fracasso?**  
     Um visual genérico "template de IA/SaaS" cheio de enfeites que prejudiquem a leitura de tabelas densas; falta de distinção visual clara entre dado real, ausente e sugerido por IA; ou um layout difícil de implementar e integrar ao nosso backend Python.

193. **Qual aspecto da identidade possui maior prioridade?**  
     Em ordem: **1º Clareza e semântica visual dos dados na interface** (ergonomia de pesquisa e zero ambiguidade), **2º Coesão entre marca, webapp, gráficos científicos e relatórios PDF/DOCX**, **3º Símbolo/logotipo forte e versátil**.

194. **Existe alguma expectativa estética inegociável?**  
     - **Sobriedade editorial científica** (zero clichê neon/AI hype);
     - **Leitura impecável em tabelas densas** com fonte monoespaçada para IDs/DOIs/ORCIDs;
     - **Diferenciação visual inequívoca** entre observado, normalizado, ausente na fonte, sugestão IA e aprovado por humano;
     - **Coerência cromática acessível a daltonismo** nos grafos e matrizes.

195. **Quais elementos são negociáveis?**  
     Tom exato das variações secundárias de azul/teal, estilo específico da família tipográfica open-source (ex.: *Inter* vs *IBM Plex Sans* vs *Plus Jakarta Sans*), presença ou não de serifada em títulos de capa de PDF e microdetalhes de layout das páginas internas.

196. **Quem participará da aprovação?**  
     O pesquisador idealizador/responsável e, na validação de uso prático, os colegas do grupo de pesquisa PBL 3. *(Ajustar caso queira incluir o orientador/professor.)*

197. **Como serão avaliadas as propostas?**  
     Por 5 critérios objetivos: (1) aderência à personalidade científica da marca, (2) legibilidade em telas reais densas (especialmente Telas 1, 3, 8 e 11), (3) clareza da semântica de estados/erros/ausências, (4) versatilidade do logotipo (favicon a capa A4) e (5) viabilidade técnica de implementação em React + Tailwind + tokens.

198. **Existe um orçamento estabelecido?**  
     *(A preencher pelo pesquisador conforme o acordo com o designer — ex.: projeto acadêmico com escopo focado em identidade visual essencial + guia de tokens/UI para implementação via Google AI Studio e equipe interna.)*

199. **Existe um prazo ou evento associado ao lançamento?**  
     *(A preencher pelo pesquisador conforme o calendário das entregas dos Blocos IV–VI do PBL 3 no PPGCI-UFES.)*

200. **Qual percepção você deseja que o primeiro usuário tenha após cinco minutos de utilização?**  
     *"Isto foi construído por alguém que realmente entende como a pesquisa científica funciona: consigo ver exatamente de onde veio cada dado, o que está faltando, o que é sugestão e o que eu já aprovei — e sei que posso explorar e curar o corpus inteiro sem medo de perder rigor nem controle."*
