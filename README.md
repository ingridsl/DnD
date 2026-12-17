# DnD — Mesa do Mestre

Aplicação inicial para apoiar o GM de Dungeons & Dragons. O frontend em React apresenta a página de boas-vindas e consulta a API Python para confirmar a conexão ao banco SQL Server.

## Requisitos

- Python 3.10 ou superior
- Node.js 18 ou superior
- SQL Server disponível em `localhost:1433`, com o banco `DnD`
- Microsoft ODBC Driver 17 ou 18 for SQL Server instalado no Windows

> A configuração JDBC fornecida é específica de aplicações Java. Para o backend Python, esta aplicação usa `pyodbc` e o driver ODBC da Microsoft.

## Uso diário (sem terminal)

1. Uma vez, e sempre que quiser atualizar o programa com as últimas mudanças, execute `Atualizar Mesa do Mestre.bat`. Ele instala as dependências, compila o frontend e cria o atalho **Mesa do Mestre** (com ícone) na área de trabalho.
2. No dia a dia, abra o atalho **Mesa do Mestre** (ou `Mesa do Mestre.bat`). Ele inicia a API, que também serve o frontend compilado, e abre `http://localhost:8002` como aplicativo. O SQL Server precisa estar em execução.

O programa só muda quando você executa `Atualizar Mesa do Mestre.bat`. Para fechar, feche a janela do aplicativo e a janela minimizada "Mesa do Mestre - servidor". O ícone pode ser regenerado com `launcher\gerar-icone.ps1`.

## Configuração do backend

No PowerShell:

```powershell
cd backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

Edite `backend/.env` com usuário e senha do SQL Server. A API carrega esse arquivo ao iniciar:

```powershell
cd backend

uvicorn main:app --reload --port 8002
```

A API ficará disponível em `http://localhost:8002`. O endpoint `GET /api/status` executa `SELECT 1` e informa o estado da conexão. Se o banco ou as configurações estiverem indisponíveis, responde com HTTP 503.

## Configuração do frontend

Em outro terminal:

```powershell
cd frontend
npm install
npm run dev
```

Abra `http://localhost:5173`. O Vite encaminha as chamadas `/api` para o backend em `localhost:8002`.

## Catálogo inicial de monstros

Com o ambiente virtual do backend ativado e `backend/.env` configurado, importe o conjunto aberto do SRD 5.1:

```powershell
cd backend
python import_srd.py
```

O importador busca apenas slug, nome em inglês, tipo e nível de desafio da API Open5e; calcula XP pela tabela do SRD e grava esses metadados em `dbo.MonsterCatalog`. A fonte é o SRD 5.1 da Wizards of the Coast, via Open5e; blocos de estatísticas e descrições não são importados.

Para acrescentar os pares de nome/página legíveis do índice compilado pelo usuário, execute também:

```powershell
python import_index_pairs.py
```

O importador faz correspondências pelos nomes e guarda as páginas inglesa e portuguesa separadamente. Pares não confirmados pelo OCR permanecem fora do catálogo para revisão. O SRD e os pares legíveis ainda não equivalem à lista completa do Livro dos Monstros.

Na página `/monstros`, cadastre criaturas pelo nome em inglês e, opcionalmente, em português. Marque **Homebrew** apenas para criações próprias; a coluna e o filtro identificam essas criaturas, enquanto os registros existentes não são homebrew. No primeiro cadastro, a API acrescenta a coluna ao banco existente (o usuário do banco precisa ter permissão para alterar a tabela). Clique nos cabeçalhos da tabela para ordenar os resultados. Nomes, tipo, ND, XP e páginas dos livros são editados individualmente pelo ícone de lápis que aparece ao passar o mouse sobre um valor; campos vazios mostram a ação para preenchê-los. Os importadores podem sobrescrever nomes e outros dados dos registros importados ao serem executados novamente. O ícone amarelo à esquerda do nome sinaliza informações ausentes. Passe o mouse sobre `ND` para ver uma explicação resumida. A página `/tipos` permite cadastrar os tipos disponíveis no seletor do bestiário; os tipos existentes no catálogo são adicionados automaticamente à lista. A página `/atributos` apresenta os atributos, as perícias em português e inglês e uma tabela de dificuldade (CD/DC). Em `Aventura`, `/fichas/criar` cadastra NPCs e `/fichas/partida` simula encontros.

Monstros homebrew podem ser excluídos pela lixeira no bestiário, após confirmação. A exclusão é permanente; encontros e fichas existentes podem manter referências ao monstro removido.

O resumo informa o total de monstros incompletos em todo o bestiário, independentemente dos filtros aplicados.

Na página inicial, o gráfico mostra a distribuição de todos os monstros cadastrados por tipo, incluindo os que ainda não têm tipo.

Em `/fichas/criar`, use **Carregar ficha cadastrada** para editar um NPC existente. Selecione **Nova ficha** para começar outra ficha.

Na base da ficha, escolha preenchimento manual, um monstro do bestiário ou uma das 12 classes básicas. Para uma classe, informe a raça e selecione o nível e, quando aplicável, os truques, magias conhecidas ou preparadas e espaços restantes; magos também têm grimório e bruxos têm Magia de Pacto e Arcanos Místicos. A raça é um campo livre e não altera automaticamente os atributos. O limite de magias preparadas usa o valor de atributo informado. Bardo pode escolher magias de outras classes pelos Segredos Mágicos. É possível salvar escolhas parciais. Mudar classe ou nível limpa as escolhas de magia após confirmação. Os dados de classe e magia usam o SRD 2014 da [D&D 5e API](https://www.dnd5eapi.co/) e precisam de internet; subclasses e suas magias adicionais ainda não são suportadas.

Para um NPC baseado em monstro, marque **Adicionar magias e espaços de magia manualmente**. Selecione livremente as magias do catálogo SRD e informe, para cada círculo, o máximo e os espaços restantes (até 99 por círculo). A seleção usa o catálogo Open5e e precisa de internet; as magias selecionadas permanecem salvas na ficha.

## Simulação de encontros

Em `/fichas/partida`, informe a quantidade de jogadores e o nível compartilhado dos personagens, acrescente monstros do bestiário e selecione NPCs cadastrados como aliados ou inimigos. O nível de classe de NPCs aliados é preenchido automaticamente quando disponível e pode ser ajustado como nível equivalente; fichas sem classe precisam de um nível estimado pelo mestre. Inimigos usam o XP cadastrado, que pode ser ajustado na simulação sem alterar a ficha. Ao carregar um encontro salvo, o XP do encontro é substituído pelo valor atual do cadastro do monstro ou da ficha de NPC, inclusive quando houver ajuste manual anterior. A página usa os limiares por nível e o multiplicador de quantidade e tamanho do grupo das [regras oficiais de 2014](https://www.dndbeyond.com/sources/dnd/basic-rules-2014/building-combat-encounters). Inimigos muito mais fracos podem ser excluídos manualmente da contagem do multiplicador, mantendo seu XP no total. O XP ajustado avalia a dificuldade, não a recompensa; o resultado é uma estimativa e não considera automaticamente terreno, recursos ou estratégia.

Monstros exibem o ND e as páginas cadastradas em português e inglês. NPCs baseados em monstros mostram o monstro de origem, seu ND e suas páginas; o XP do NPC continua sendo o de sua própria ficha. NPCs aliados ou inimigos com magias de classe ou configuradas manualmente mostram truques e magias por círculo, com links para as referências e espaços de magia para marcar. Os espaços começam com os valores restantes da ficha e são independentes para cada NPC. Nomeie e salve o encontro para conservar seus participantes e espaços marcados; selecione-o em **Carregar encontro** para continuar a edição e salvar novamente. As alterações não modificam as fichas originais.

Em `/aventuras`, cadastre ou edite aventuras com nome obrigatório e nível inicial recomendado e descrição opcionais. Selecione uma aventura para ver seus encontros, abri-los ou criar um novo encontro já vinculado a ela. Na tela de encontros, escolha uma aventura em **Aventura do encontro** e salve; encontros existentes também podem ser associados, movidos ou deixados sem aventura. A lista de encontros salvos apresenta os encontros agrupados. O primeiro cadastro cria tabelas no banco e requer permissão para isso.

Para excluir uma aventura, selecione-a e use **Excluir aventura**. Após confirmação, a aventura e todos os encontros associados são excluídos permanentemente.

Se o SQL Server negar permissões ao salvar um encontro, um administrador pode criar as tabelas e conceder acesso somente a elas. Execute no banco `DnD`, substituindo `[usuario_da_aplicacao]` pelo usuário de banco configurado no backend:

```sql
IF OBJECT_ID(N'dbo.Encounters', N'U') IS NULL
    CREATE TABLE dbo.Encounters (
        EncounterId INT IDENTITY(1,1) PRIMARY KEY,
        Name NVARCHAR(100) NOT NULL,
        EncounterData NVARCHAR(MAX) NOT NULL
    );
IF OBJECT_ID(N'dbo.EncounterAdventures', N'U') IS NULL
    CREATE TABLE dbo.EncounterAdventures (
        EncounterId INT NOT NULL PRIMARY KEY REFERENCES dbo.Encounters(EncounterId),
        AdventureId INT NOT NULL REFERENCES dbo.Adventures(AdventureId)
    );
GRANT SELECT, INSERT, UPDATE, DELETE ON OBJECT::dbo.Encounters TO [usuario_da_aplicacao];
GRANT SELECT, INSERT, UPDATE, DELETE ON OBJECT::dbo.EncounterAdventures TO [usuario_da_aplicacao];
GRANT SELECT, DELETE ON OBJECT::dbo.Adventures TO [usuario_da_aplicacao];
```

Crie uma aventura antes de executar o script, para que `dbo.Adventures` exista. O administrador precisa de permissão `REFERENCES` nas tabelas referenciadas para criar a tabela de associação. Se houver permissões `DENY` conflitantes, elas também precisam ser revistas.

As magias e a progressão de cada NPC são consultadas novamente ao carregar o encontro, usando sua ficha atual.

## Compêndio de feitiços e equipamentos

As páginas `/feiticos`, `/armas` e `/escudos` exibem listas pesquisáveis com dados básicos e links externos nos nomes. A lista de armas indica o atributo para o ataque: Força para ataques corpo a corpo, Destreza para armas à distância e Força ou Destreza para armas com acuidade. O bônus total também depende da proficiência e dos demais valores do personagem. Os feitiços vêm do SRD 5.1 via [Open5e](https://api.open5e.com/v1/spells/?document__slug=wotc-srd); armas e escudos usam os dados das regras de 2014 da [D&D 5e API](https://www.dnd5eapi.co/). O backend consulta essas fontes ao carregar cada catálogo, portanto é necessária conexão à internet. As referências externas podem estar em inglês.
