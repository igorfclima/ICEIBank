# Sprint 1

## Parte B: Relógio de Lamport

**1. Por que max entre local e recebido, mais 1, e não só o timestamp recebido?**

Para o contador nunca retroceder. O max mantém a monotonicidade e o mais 1 deixa o recebimento posterior ao envio.

**2. Agência 0 no contador 10 recebe timestamp 3. Novo valor?**

O novo valor é max de 10 e 3, mais 1, igual a 11. A agência rápida ignora valores baixos vindos de uma agência lenta. O número de Lamport ordena causalidade, não mede tempo real nem volume de trabalho.

## Parte D: Transferências

**1. Por que local não usa ao_enviar e ao_receber, e entre agências usa?**

Na transferência local o débito e o crédito acontecem no mesmo processo, sob o mesmo relógio, então dois evento_local já ordenam tudo. Na transferência entre agências os relógios são diferentes, então a origem marca o envio com ao_enviar e manda o timestamp junto, e o destino faz ao_receber para não ficar atrás da origem e manter a ordem débito antes de crédito.

**2. O saldo da origem foi revertido após o erro?**

Não foi. O débito foi aplicado, de 50 para 35, a agência de destino caiu, veio a resposta 502 e o crédito nunca ocorreu. O sistema fica inconsistente, com dinheiro sumido, e só resta o registro TRANSFERENCIA_FALHOU no log, sem nenhuma compensação automática.

**3. Duas formas de corrigir no Sprint 4:**

Uma é o 2PC, em que um coordenador pergunta a origem e destino se podem efetivar e só confirma se ambas votarem sim, senão manda todas abortarem. Outra é a Saga, em que cada passo tem uma ação compensatória, de modo que se o crédito falha o débito é estornado para desfazer o efeito parcial.

## Parte E: Linha do tempo unificada

**Observação do passo 3:**

Apareceram empates de timestampLamport entre agências diferentes, por exemplo três CRIAR_CONTA em Lamport 1, uma em cada agência. Esses eventos são concorrentes, porque nenhuma agência trocou mensagem com a outra antes deles, então nada obriga uma ordem. Comparando com a horaParede, a ordem física nem sempre bate com a ordem de Lamport.

**1. Timestamps diferentes sem saber se um influenciou o outro:**

Um timestamp menor que outro pode significar que o primeiro causou o segundo ou apenas que os dois são concorrentes e o número ficou menor por acaso. O relógio de Lamport não distingue os dois casos, então um número menor não autoriza concluir que houve influência.

**2. Lamport sozinho basta para distinguir concorrente de aconteceu antes?**

Não basta. Ele garante só a ida, ou seja, se um evento causou outro então a ordem numérica segue, mas a volta não vale. Para afirmar com certeza que dois eventos são concorrentes é preciso o relógio vetorial do Sprint 2.

## Parte F: Autenticação JWT

**Decisões de design:**

As credenciais são usuário e senha, enviados em POST /auth/login, porque quem usa o sistema neste sprint é o operador da agência e não o correntista, e as contas ainda não têm dono nem senha própria. O usuário único admin vem das variáveis de ambiente USUARIO e SENHA, e o segredo de assinatura fica em JWT_SECRET. A expiração do token é de uma hora. A biblioteca usada é a PyJWT, com o algoritmo HS256. A rota creditar-remoto também exige token, e a agência de origem repassa o cabeçalho Authorization que recebeu do frontend. Como as três agências compartilham o mesmo JWT_SECRET, deixar essa rota aberta criaria um caminho sem autenticação para creditar qualquer conta, bastando falar direto com a porta da agência de destino. Um token de serviço dedicado entre agências seria mais correto em produção, por separar credencial de usuário de credencial de sistema, mas é uma complexidade que não se paga neste sprint.

**1. Autenticação x autorização, qual a implementação verifica?**

A implementação verifica só autenticação. Qualquer requisição com um JWT válido passa, e não há vínculo entre o sub do token e o dono da conta, então um usuário autenticado consegue sacar de uma conta que não é dele. Faltaria a camada de autorização, que checaria se quem pede a operação é o dono da conta.

**2. Por que validar o JWT não precisa de banco a cada requisição?**

Validar o token é recalcular a assinatura HMAC sobre o cabeçalho e o payload com a mesma chave e comparar, uma operação local sem acesso a disco, e os dados da sessão como usuário e expiração vão dentro do próprio token. Guardar sessões em memória obrigaria o servidor a consultar uma tabela a cada requisição e amarraria o cliente à instância que criou a sessão. Com JWT qualquer instância valida qualquer token sabendo apenas a chave, o que permite escalar na horizontal sem estado compartilhado.

**3. E se a chave secreta vazar?**

Qualquer pessoa passa a forjar tokens válidos com qualquer identidade e qualquer expiração, e o servidor não distingue um token forjado de um legítimo, então a autenticação fica totalmente comprometida. A correção é rotacionar a chave na hora, o que invalida todos os tokens em circulação, e usar expiração curta com refresh token para reduzir a janela de exposição.

## Parte G: Frontend

**Tecnologia:**

O frontend é feito em Next.js 16 com App Router, React, TypeScript e Tailwind. Há uma landing page de marketing na raiz, no estilo do site da Phantom mas em português, e o app fica na rota app. O backend passou a enviar cabeçalhos CORS através da flask-cors para o front em outra porta conseguir consumir a API.

**1. Como o frontend reenvia o token a cada requisição?**

No login o token recebido é gravado no localStorage, em lib/session.ts. Toda chamada à API passa por um único wrapper de fetch, em lib/api.ts, que lê o token da sessão e injeta o cabeçalho Authorization Bearer antes de enviar. Nenhum componente monta esse cabeçalho manualmente.

**2. O que acontece se o token expirar no meio do uso?**

O wrapper transforma qualquer resposta que não seja de sucesso em um ErroApi com o status. O hook controlador, em hooks/useBanco.ts, detecta o status 401 com sessão ativa, limpa o localStorage, volta para a tela de login e mostra a mensagem de sessão expirada pedindo novo login. É um aviso explícito na interface, não um erro genérico no console.

**3. Onde estão o Model, a View e o Controller?**

O Model é o lib/session.ts, que guarda token e agência de entrada no localStorage, junto com o estado do React mantido pelo hook, como a conta em foco e os avisos. A View são os componentes em components/app, que apenas recebem props e disparam callbacks e não falam com a API. O Controller é o hook hooks/useBanco.ts, que reage aos eventos da view, chama a camada de serviço em lib/api.ts, atualiza o estado e devolve tudo para a view redesenhar. A separação ficou clara e as dependências fluem numa direção só, da view para o controller e daí para api e model. Com React a fronteira entre view e controller é menos rígida que no MVC clássico, porque a view é função do estado e não é redesenhada à mão, mas cada arquivo mantém uma responsabilidade única.

## Funcionalidade adicional: histórico de transações por conta

O endpoint GET /contas/id/historico, protegido por JWT, lista os últimos eventos da conta, do mais recente para o mais antigo, com limite padrão de 10 e máximo de 100. Os eventos vêm do log da agência, filtrados pelo papel da conta em cada um, então o débito aparece para a origem e o crédito para o destino. Escolhi essa funcionalidade porque aproveita o registro de eventos que já existe e dá um extrato sem criar armazenamento novo.

# Sprint 2

## Parte B: Relógio vetorial

**1. O que acontece com o vetor se o sistema crescer para 10 agências?**

Cada vetor passa a ter 10 posições e cada mensagem carrega 10 inteiros, então o custo cresce linearmente com o número de agências. Com 10 não é problema, mas com milhares seria.

**2. V1 igual a 3,1,0 e V2 igual a 3,2,0. Qual veio primeiro?**

V1 veio antes. Ele é menor ou igual a V2 em todas as posições e menor na posição 1, com 1 contra 2.

**3. V1 igual a 3,1,0 e V2 igual a 1,3,0. Qual veio primeiro?**

São concorrentes. V1 é maior na posição 0 e V2 é maior na posição 1, então nenhum domina o outro e nenhum pode ter influenciado o outro.

## Parte C: Publish/Subscribe entre agências

**1. O que aconteceu quando a Agência 1 voltou?**

A fila reteve a mensagem enquanto a agência estava fora, e ao voltar ela foi entregue. Com as contas só em memória, que é o cenário do roteiro e corresponde a PERSISTENCIA igual a 0, a conta 1 não existia mais, então o consumidor registrou CREDITO_REMOTO_FALHOU e a mensagem foi para a fila de mortas. A mensageria não falhou, o problema foi de estado. Com a persistência ligada, que é o padrão, a conta voltou do disco e o crédito foi aplicado.

**2. O que melhorou em relação ao Sprint 1 e o que continua em aberto?**

Melhorou que a origem não depende do destino estar no ar e que a mensagem fica retida até ser consumida. Continua em aberto que não perder a mensagem não garante que o sistema esteja correto: se o destino rejeita o crédito, o débito na origem permanece e a mensagem fica parada na fila de mortas, sem estorno. Corrigir isso exige transação distribuída, que é o tema do Sprint 4.

**3. O consumidor processar créditos sem verificar JWT é um problema de segurança?**

Era. O JWT protege só a porta HTTP, então quem tivesse a URL AMQP publicava um crédito para qualquer conta sem fazer login. Agora cada mensagem é assinada com HMAC e o consumidor rejeita as sem assinatura válida, o que foi confirmado no teste. O risco que resta é o segredo ser compartilhado entre as agências.

## Parte D: Linha do tempo causal

**1. O que torna a comparação confiável no relógio vetorial?**

O vetor guarda um contador por agência, então dá para comparar posição a posição. Se um é menor ou igual ao outro em todas as posições, houve causalidade, e se cada um é maior em alguma posição, são concorrentes. No Lamport um único inteiro não permite concluir isso.

**2. Par de eventos concorrentes encontrado no teste.**

O CRIAR_CONTA da Agência 0, vetor 1,0,0, e o CRIAR_CONTA da Agência 1, vetor 0,1,0. Faz sentido porque cada agência criou uma conta local sem trocar mensagem com a outra. Já o débito e o crédito remoto da transferência não apareceram como concorrentes, porque o crédito só existe por causa do débito.

**3. O algoritmo quadrático seria um problema com milhões de eventos?**

Seria, porque compara todos os pares. Dentro de uma agência os eventos já são ordenados pelo contador, então bastaria comparar cada evento com o último de cada outra agência, ou analisar apenas janelas de tempo.

## Funcionalidade adicional: fila de mensagens mortas

As filas das agências desviam para a fila fila-mortas as mensagens que o consumidor não consegue aplicar, como um crédito para conta inexistente, junto com o motivo da rejeição. Escolhi essa funcionalidade porque ela resolve o problema exposto pelo teste de resiliência: em vez de o valor se perder sem rastro, a mensagem fica retida para inspeção. No teste a fila de mortas foi de 0 para 1 mensagem, com o payload preservado.

## Decisões de projeto além do roteiro

Cada transferência tem um idTransferencia, e o consumidor descarta mensagens repetidas com esse id, o que foi testado inclusive depois de reiniciar a agência. O estado de cada agência, incluindo o vetor do relógio, é gravado em disco a cada operação, e a variável PERSISTENCIA igual a 0 desliga isso para reproduzir o cenário do roteiro. O débito e a mensagem pendente são gravados juntos, e uma thread republica o que sobrar, então a transferência não se perde se o broker estiver fora ou o processo cair.

Foi implementada autorização com dois papéis, operador e cliente, e cada conta tem um dono. O cliente só acessa as próprias contas e recebe 403 nas demais, e receber transferência não exige ser dono do destino. Os eventos também são publicados em uma fila de auditoria, e o script auditoria.py monta um log central, lido por mesclar_logs com a opção central. Por fim, o Flask atende em várias threads, então o estado é protegido por uma trava.

# Sprint 3

## Parte A: Mensagens de eleição e coordenador

**1. Por que o Bully elege o maior id e não o menor?**

Porque precisa ter uma regra que todo mundo conheça para saber quem ganha. Escolheram o maior. Se fosse o menor também funcionaria, só mudaria quem pergunta para quem.

**2. Mais de uma agência declarar TORNOU_LIDER na subida é um bug?**

Não é bug. Cada agência que sobe começa a própria eleição, e a Agência 2 recebeu várias e foi declarando líder de novo. No meu teste ela declarou três vezes em uns 1,4 segundos. No fim todas concordaram que a líder era a 2.

**3. A rota de eleição sem autenticação é um problema de segurança?**

É sim, porque qualquer um que souber a URL pode mandar uma líder falsa. Eu usei a assinatura HMAC do Sprint 2 nas mensagens. Quando mandei sem assinatura deu 403 e a líder não mudou.

## Parte B: Heartbeat e failover automático

**1. O que aconteceria com um heartbeat de 100 ms e com um de 60 segundos?**

Com 100 ms ficaria perguntando toda hora e gastaria rede à toa. Com 60 segundos demoraria um minuto para perceber que a líder caiu. Por isso usei 3 segundos, que dá para mudar na variável HEARTBEAT_MS.

**2. É desejável a agência que voltou tomar a liderança de volta?**

Faz parte do Bully, e no teste a Agência 2 pegou a liderança de volta quando voltou. Pode dar problema se trocar de líder bem no meio de uma operação importante.

**3. O que acontece se a rede estiver lenta e passar de 1 segundo?**

A agência lenta parece que caiu e começa uma eleição sem precisar. Dá para aumentar o tempo na variável BULLY_TIMEOUT_MS.

## Parte C: Observando a eleição

**1. Quantas vezes a liderança mudou de mãos na subida e isso tem custo?**

No meu teste foram três TORNOU_LIDER, todos da Agência 2. Tem custo porque cada eleição manda várias mensagens e cada uma vira evento no log, mesmo o resultado final sendo o mesmo.

## Parte D: App Flutter

**1. Como o app decide a frequência de consulta?**

Consulta a cada 5 segundos na aba Agências e a cada 15 nas outras. Se fosse mais rápido gastaria mais bateria e internet. Se fosse mais devagar demoraria para mostrar a troca de líder.

**2. O que o app faz quando duas agências respondem líderes diferentes?**

Ele mostra Eleição em andamento e não escolhe nenhuma. Na próxima consulta isso se resolve sozinho.

**3. O que foi reaproveitado do frontend web e o que mudou por ser mobile?**

Reaproveitei a ideia do login com JWT, o tratamento do 401 e a separação entre tela e API. O que mudou foi o token ficar no armazenamento seguro do celular, as abas embaixo e a tela precisar funcionar sem internet.

## Parte E: Sincronização offline-first no backend

**1. Por que comparar o vetor inteiro e não só o saldo?**

Porque o saldo pode ficar igual mesmo com coisas acontecendo. Um depósito e um saque do mesmo valor deixam o saldo igual, mas o vetor muda e a agência percebe.

**2. Por que qualquer mudança no vetor vira conflito?**

Porque o vetor é da agência e não da conta. Qualquer operação na agência mexe nele, mesmo de outra conta. Para ficar mais preciso precisaria de um vetor por conta.

**3. O que o app deve fazer quando a sincronização é recusada?**

Perguntar para a pessoa. O app guarda o saldo real e mostra um aviso com três opções: aplicar, descartar ou decidir depois. Não faz nada sozinho.

## Parte F: App Flutter offline-first

**1. Qual biblioteca de armazenamento local foi escolhida?**

Escolhi o drift. Ele tem tabelas com tipo e atualiza a tela sozinho quando a fila muda. Pensei no sqflite, que é mais simples mas sem isso, e no Hive, que não filtra bem.

**2. O que acontece na tela quando a sincronização é recusada com 409?**

A operação fica na lista com o chip Conflito, o saldo real aparece no lugar do antigo e o botão Resolver abre uma janela com as opções. Escolhi assim porque só a pessoa sabe se ainda quer fazer a operação.

**3. Qual o risco da UI otimista num app bancário e como o design o reduz?**

O risco é a pessoa achar que o dinheiro já está na conta. Para reduzir, o saldo aparece escrito como provisório, o cartão fica com marca d'água e o saldo confirmado aparece logo embaixo.

## Funcionalidade adicional: indicador de agências ativas

O app e o web mostram quais agências estão respondendo, com Ativa, Líder ou Fora do ar. Escolhi porque usa a mesma consulta do painel de líder e mostra a queda de uma agência antes da nova eleição. No teste, quando derrubei a Agência 2, ela apareceu como Fora do ar e a líder passou a ser a 1.

## Decisões de projeto além do roteiro

Cada operação do app tem um idOperacao, então se a resposta se perder e o app mandar de novo, a agência não aplica duas vezes. Depois que uma operação sincroniza, as próximas da fila pegam o vetor novo, porque um teste meu mostrou que sem isso a segunda dava conflito sozinha. O app manda cada operação para a agência dona da conta, calculada por id módulo 3. A agência de entrada só serve para o login e para a cor do tema.


# Sprint 4

## Parte A: Persistência, containers e rotas internas protegidas

**1. Por que gravar em um arquivo temporário e depois renomear?**

Porque se a agência cair no meio de uma escrita direta, o arquivo definitivo fica pela metade, com o JSON quebrado, e ela não consegue ler o estado quando voltar. Com o temporário, o arquivo definitivo é sempre o antigo inteiro ou o novo inteiro, porque o renomear é atômico. O fsync garante que os dados já estão no disco antes da troca.

**2. O que acontece se o volume for removido e os containers recriados?**

As contas somem, porque o disco do container desaparece junto com ele. Num 2PC o participante esqueceria a promessa do voto SIM e a reserva do dinheiro. Quando o coordenador mandasse a decisão, ele não saberia o que aplicar, e a transferência ficaria debitada de um lado e não creditada do outro.

**3. A falta de persistência do relógio vetorial pode violar a causalidade?**

Pode. Se a agência estava em [5,2,1] e reinicia em [0,0,0], o próximo evento dela sai com um vetor menor que os anteriores e a linha do tempo causal o coloca antes ou como concorrente, na ordem errada. A correção simples é gravar o vetor junto com o estado. No meu projeto isso já é feito desde o Sprint 3, então o vetor volta do arquivo. O risco que sobra é uma queda entre incrementar o vetor e gravar o arquivo.

**4. Quais os limites do token interno?**

É um segredo só para todas as agências. Quem descobrir o token chama qualquer rota interna de qualquer agência, e uma agência comprometida pode fingir ser outra. O token também pode vazar em log ou na lista de variáveis do container, e trafega em HTTP sem criptografia. Mais robusto seria TLS mútuo, rede privada entre os containers e um token diferente por agência com rotação.

## Parte B: O participante do 2PC

**1. Por que gravar a promessa em disco antes de responder SIM?**

Porque o SIM é uma promessa de que a agência vai conseguir aplicar a operação. Se ela respondesse primeiro e caísse antes de gravar, voltaria sem lembrar da promessa nem da reserva. O coordenador mandaria o COMMIT e a agência não saberia o que aplicar, ou o dinheiro reservado já teria sido gasto por outra operação.

**2. O que significa ser idempotente e por que a rede obriga isso?**

Significa que receber a mesma pergunta ou a mesma decisão duas vezes tem o mesmo efeito de receber uma vez só. A rede pode perder a resposta e o coordenador repete a mensagem, ou entregar a mesma mensagem duas vezes. Sem isso, um COMMIT repetido debitaria o valor duas vezes.

**3. Por que o participante em dúvida não pode abortar sozinho?**

Porque ele só sabe que prometeu. O coordenador pode ter decidido COMMIT e as outras agências já terem aplicado. Se ele abortasse sozinho, uma agência creditaria e a outra liberaria o débito, e o dinheiro seria criado do nada. Por isso ele fica perguntando ao coordenador até ter resposta.

**4. Por que reservar na fase 1 em vez de debitar direto?**

Porque o débito só vale se a transação inteira confirmar. Se debitasse logo e depois abortasse, seria preciso estornar. A reserva segura o dinheiro sem tirá-lo da conta. Sem ela, duas transferências ao mesmo tempo com saldo de 100 e valor de 80 votariam SIM as duas, e no COMMIT o saldo ficaria negativo. Com a reserva, a segunda vê só 20 disponíveis e vota NAO.

## Parte C: O coordenador, a recuperação e a nova transferir

**1. Por que gravar a decisão em disco antes de comunicá-la?**

Porque a decisão é o ponto sem volta. Se o coordenador avisasse primeiro e caísse antes de gravar, alguns participantes já teriam aplicado o COMMIT e ele voltaria sem lembrar de nada. Pelo aborto presumido ele decidiria ABORT, e as agências ficariam em desacordo, com dinheiro criado ou perdido. Gravando antes, ao voltar ele sabe a decisão e só precisa entregá-la de novo.

**2. Por que o aborto presumido é seguro na fase 1 e presumir COMMIT não seria?**

Porque na fase 1 nenhuma decisão foi tomada. Ninguém recebeu COMMIT, então ninguém aplicou nada, e abortar só libera as reservas. Presumir COMMIT seria perigoso porque o coordenador perdeu os votos e não sabe se alguém votou NAO. Confirmar assim poderia creditar uma conta cujo débito nunca foi possível.

**3. Ser coordenadora e participante da mesma transação causa problema?**

Não. Os papéis são separados no código e a agência chama a si mesma por HTTP, como chamaria outra. O cuidado é não segurar a trava do estado enquanto espera uma resposta HTTP, senão a agência esperaria por ela mesma e travaria. O código só pega a trava para mudar o estado, e solta antes de chamar a rede.

**4. O que o 2PC garante que o Sprint 2 não garantia, e quanto custa?**

Garante atomicidade: o débito e o crédito acontecem os dois ou nenhum dos dois. No Sprint 2 a agência debitava e depois publicava, então se o crédito falhasse, como numa conta inexistente, o dinheiro sumia. O custo é a latência de duas rodadas de mensagens e a disponibilidade, porque todos precisam estar no ar e, se o coordenador cai depois dos votos, o dinheiro reservado fica preso até ele voltar.

## Parte D: Testes de falha

Rodei as três agências direto no Python, sem Docker, e derrubei e subi os processos na mão no lugar do restart do compose. A soma dos saldos das contas 0, 1, 2 e 3 era 4000 antes de cada cenário e continuou 4000 depois de todos. Nenhuma reserva ficou presa no fim de nenhum cenário.

**Cenário 1: participante fora do ar na fase 1**

Parei a agência 1 e transferi 100 da conta 0 para a conta 1. Esperava ABORT por timeout. A agência 0 votou SIM e reservou, a agência 1 não respondeu, o coordenador registrou 2PC_VOTO_TIMEOUT e 2PC_DECISAO_ABORT, e a agência 0 registrou 2PC_ABORT_APLICADO. O cliente recebeu 422 com a mensagem de que a agência não respondeu a tempo, e a conta 0 ficou com saldo 1000 e reservado 0.

**Cenário 2: participante cai depois de votar**

Subi a agência 1 com o ponto participante-apos-votar e transferi 100 da conta 0 para a conta 1. Esperava que o coordenador contasse a falta de resposta como NAO e decidisse ABORT, e que a agência 1 descobrisse isso ao voltar. Foi isso que aconteceu. A agência 1 gravou 2PC_VOTO_SIM e caiu, o coordenador registrou 2PC_VOTO_TIMEOUT e 2PC_DECISAO_ABORT, e quando a agência 1 voltou ela registrou 2PC_RESOLVIDA_POR_CONSULTA com ABORT. Numa primeira rodada a decisão chegou antes pela reentrega do coordenador, sem consulta. Os dois caminhos existem e ganha o que chegar primeiro.

**Cenário 3: coordenador cai antes de decidir**

Subi a líder, a agência 2, com o ponto coordenador-antes-de-decidir. As agências 0 e 1 registraram 2PC_VOTO_SIM e a líder caiu. O cliente recebeu 503. Com a líder fora, a conta 0 ficou com saldo 1000, reservado 100 e disponível 900. Quando a líder voltou, registrou 2PC_ABORTO_PRESUMIDO, e as agências 0 e 1 registraram 2PC_RESOLVIDA_POR_CONSULTA com ABORT. Os saldos voltaram ao normal e a reserva foi liberada.

**Cenário 4: coordenador cai depois de decidir**

Subi a líder com o ponto coordenador-apos-decidir. A líder registrou 2PC_DECISAO_COMMIT e caiu antes de entregar. O cliente recebeu 503, mas quando a líder voltou as agências 0 e 1 registraram 2PC_RESOLVIDA_POR_CONSULTA com COMMIT e a transferência se completou, com 100 a menos na conta 0 e 100 a mais na conta 1. O cliente viu um erro e a transferência aconteceu mesmo assim.

**Cenário 5: o bloqueio**

Repeti o cenário 3 e não subi a líder. Depois de 8 segundos, as agências 0 e 1 registraram 2PC_BLOQUEADA_AGUARDANDO_COORDENADOR. A conta 0 ficou com saldo 900, reservado 100 e disponível 800. Um saque do saldo inteiro foi recusado, e um saque só do disponível foi aceito, e depois depositei o valor de volta. O roteiro espera 422 na recusa, mas a minha API responde 400 para saldo insuficiente desde o Sprint 1, então deixei assim. Quando subi a líder, ela registrou 2PC_ABORTO_PRESUMIDO, as duas agências consultaram, receberam ABORT e o bloqueio acabou.

**1. Por que o participante ter votado SIM em disco não gera inconsistência no cenário 2?**

Porque votar SIM é uma promessa e não uma decisão. Quem decide é só o coordenador, e ele contou a falta de resposta como NAO. Como o COMMIT exige todos os votos SIM, ninguém aplicou nada. Quem vence é o coordenador. O participante descobre porque recebe a decisão de novo ou porque pergunta o status do coordenador quando volta.

**2. O bloqueio do cenário 5 é falha de segurança ou de disponibilidade?**

É de disponibilidade. O dinheiro não foi criado nem perdido e os saldos continuam certos, só não anda enquanto o coordenador está fora. Segurança é nada de errado acontecer e disponibilidade é algo de bom acabar acontecendo. Aqui o protocolo continua seguro, mas perde a vivacidade, porque os participantes não conseguem progredir sozinhos.

**3. Receber erro e a transferência acontecer depois é aceitável para um banco?**

Não do jeito que está. O cliente pode achar que falhou e repetir, e aí a transferência acontece duas vezes. A API deveria devolver o txId logo no início ou aceitar uma chave de idempotência escolhida pelo cliente, e ter uma rota para consultar o resultado real de um txId, como o comprovante da Parte F. No meu código o 503 não traz txId, porque o coordenador caiu antes de responder.

**4. Se a líder cair e o Bully eleger outra, quem resolve as transações em andamento?**

Ninguém além da líder antiga. Os participantes guardam o id do coordenador e continuam perguntando só a ele, e a nova líder não sabe dessas transações. O código cobre a volta da líder antiga, que decide ABORT no que estava na fase 1 e reentrega o que já estava decidido. Mas se ela nunca voltar, o dinheiro fica preso para sempre. Faltaria replicar o registro de decisões entre as agências, ou deixar os participantes se consultarem entre si, ou usar um protocolo que tolere a queda do coordenador, como Paxos ou Raft.

## Parte E: Observabilidade das transações

Depois de uma transferência bem-sucedida, o script transacoes.py mostrou que cada agência só conhece o seu papel. A agência 0 mostrou um participante de DEBITO com estado COMMITADO, a agência 1 mostrou um participante de CREDITO com estado COMMITADO, e a agência 2, que era a líder, mostrou o coordenador com estado CONCLUIDA e decisão COMMIT. Os estados do participante são PREPARADO, COMMITADO e ABORTADO, e os do coordenador são PREPARANDO, DECIDIDA e CONCLUIDA.

Durante o bloqueio, as agências 0 e 1 mostraram a transação nova com estado PREPARADO, que é o estado de quem votou SIM e está em dúvida. O coordenador não aparece, porque a agência 2 está fora do ar e o script mostra isso. Só depois de ela voltar é que o estado dele aparece, como DECIDIDA com ABORT e depois CONCLUIDA.

**1. Nada ser removido é um problema num sistema real?**

É. O arquivo de estado é regravado inteiro a cada mudança, então ele cresce e vai ficando mais lento e mais pesado na memória. Eu proporia apagar uma transação só depois de ela terminar e de um prazo de guarda, mantendo o histórico nos logs. O cuidado com o aborto presumido é não apagar um COMMIT antes de todos os participantes confirmarem. Se o coordenador esquecesse a transação, ele responderia ABORT para quem perguntasse, e um participante que já aplicou o COMMIT ficaria em desacordo. No meu código a transação só vira CONCLUIDA quando todos confirmam, e só essas poderiam ser apagadas.

**2. Quando o relógio vetorial ajuda mais que o horário de parede?**

Quando os horários são parecidos ou os relógios das máquinas não batem. No cenário 2, o horário mostra o voto SIM da agência 1 poucos milissegundos antes da decisão ABORT, e dá a impressão de que o coordenador decidiu depois de ver o voto. O vetor mostra que os dois eventos são concorrentes, porque o voto nunca chegou ao coordenador, e por isso ele decidiu por timeout. Fica claro quem sabia o quê em cada momento.

## Parte F: Nuvem local com LocalStack

A coordenadora publica o resultado de cada transferência em um tópico SNS logo depois de gravar a decisão, fora do caminho crítico e com timeout de 2 segundos. O SNS manda para uma fila SQS, e uma Lambda gera o comprovante no S3 e o índice no DynamoDB. Uma segunda Lambda, ligada a um API Gateway, devolve o comprovante pelo txId e responde 404 quando ele não existe. Se o LocalStack estiver fora do ar, a transferência conclui do mesmo jeito e a coordenadora registra NUVEM_PUBLICACAO_FALHOU. Depois que a nuvem volta, o comprovante daquela transferência não existe, porque a agência publica o evento uma única vez e a recuperação não publica de novo.

**1. Onde a Lambda gerar-comprovante é idempotente e quando a mesma mensagem chega duas vezes?**

Na gravação do índice. O PutItem do DynamoDB só grava se o txId ainda não existe, e se o DynamoDB responde que a condição falhou a função ignora e segue em frente. O comprovante no S3 usa sempre a mesma chave, comprovantes e o txId, então gravar de novo só sobrescreve o mesmo arquivo. A mesma mensagem chega duas vezes, por exemplo, quando a Lambda grava tudo mas demora mais que o tempo de visibilidade da fila ou cai antes de confirmar. A mensagem volta para a fila e é entregue de novo.

**2. Por que usar batchItemFailures em vez de lançar uma exceção?**

Porque com a exceção o lote inteiro volta para a fila. As mensagens que deram certo seriam processadas de novo, e uma mensagem defeituosa faria as boas repetirem sem parar. Com batchItemFailures só a mensagem que falhou volta, e as outras saem da fila.

**3. Perder o comprovante se a coordenadora cair entre decidir e publicar é aceitável?**

Para um comprovante que é só uma cortesia talvez, mas para um banco não. O padrão outbox resolve. Ao gravar a decisão, a coordenadora grava no mesmo arquivo atômico também o evento marcado como não publicado. Um laço publica os eventos pendentes e marca cada um como publicado quando o SNS confirma. Se ela cair, ao voltar republica o que ficou pendente, e a Lambda idempotente aguenta a repetição. Como decisão e evento são gravados juntos, ou existem os dois ou nenhum.

**4. Containers ou serverless para o ICEIBank, e por que o 2PC seria má ideia numa função?**

O container fica sempre ligado, guarda estado em disco, responde rápido e sem partida a frio, mas custa mesmo parado e a escala é manual. A função serverless escala sozinha, inclusive até zero, e só cobra pela execução, mas tem partida a frio, não guarda estado entre execuções e tem tempo máximo. O 2PC seria má ideia numa função porque o coordenador precisa de estado durável, de ficar esperando respostas e de reentregar decisões de tempos em tempos. A função é passageira, pode ser encerrada no meio e pode rodar duas vezes ao mesmo tempo, então não há um coordenador único e confiável.

**5. Em que a AWS real pode se comportar diferente do LocalStack?**

Nas permissões. O LocalStack por padrão não confere as políticas do IAM, então uma Lambda sem permissão para o S3 ou para o DynamoDB funciona no emulador e leva acesso negado na AWS. Também podem aparecer limites de tamanho, de tempo e de concorrência, a latência real e a partida a frio, e os custos por requisição.

## Funcionalidade adicional: endpoint de saúde

Criei o GET /saude, público, que responde o status e o número da agência. O docker compose usa essa rota no healthcheck de cada agência, então o container só aparece como saudável depois que a API responde. Escolhi porque é simples e deixa o compose ps mostrar o estado real de cada agência.

## Decisões de projeto além do roteiro

Mantive as portas 4063 a 4065 para o site e o app continuarem funcionando, e os containers usam essas mesmas portas. O RabbitMQ do Sprint 2 continua ligado e a URL dele vem do arquivo .env. O Bully passou a mandar o token interno nas eleições, e o GET /bully/lider continua público porque o app e o site consultam essa rota. As contas ganharam o campo reservado, e o saque e a transferência usam o saldo disponível.

O participante guarda cada voto pela chave txId e tipo, porque numa transferência dentro da mesma agência ela participa duas vezes da mesma transação. Corrigi o Bully para rejeitar um líder anunciado com id menor que o da própria agência e disputar a liderança. A consulta ao coordenador sobre uma transação que ele não conhece responde ABORT, que é o aborto presumido.

A transferência antiga, que debitava e publicava no RabbitMQ, foi trocada pelo 2PC. O RabbitMQ continua só na auditoria. Quem faz a transferência pode ser qualquer agência, mas quem coordena é sempre a líder do Bully. A permissão da conta de origem vai junto no pedido e é conferida pela agência dessa conta, então um cliente não move conta de outra pessoa mesmo entrando por outra agência. A sincronização offline do app também passou a usar o 2PC. A resposta da transferência continua com os campos status e erro, e o histórico da conta passou a mostrar o evento de commit aplicado.

As funções Lambda foram escritas em Python, como o resto do projeto, e a API do comprovante usa o API Gateway REST do LocalStack com integração proxy. A agência só importa o boto3 quando SNS_TOPIC_ARN está definido, então rodar sem nuvem não muda nada.
