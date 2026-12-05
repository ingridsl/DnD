# DnD — Mesa do Mestre

Aplicação inicial para apoiar o GM de Dungeons & Dragons. O frontend em React apresenta a página de boas-vindas e consulta a API Python para confirmar a conexão ao banco SQL Server.

## Requisitos

- Python 3.10 ou superior
- Node.js 18 ou superior
- SQL Server disponível em `localhost:1433`, com o banco `DnD`
- Microsoft ODBC Driver 17 ou 18 for SQL Server instalado no Windows

> A configuração JDBC fornecida é específica de aplicações Java. Para o backend Python, esta aplicação usa `pyodbc` e o driver ODBC da Microsoft.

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
uvicorn main:app --reload
```

A API ficará disponível em `http://localhost:8000`. O endpoint `GET /api/status` executa `SELECT 1` e informa o estado da conexão. Se o banco ou as configurações estiverem indisponíveis, responde com HTTP 503.

## Configuração do frontend

Em outro terminal:

```powershell
cd frontend
npm install
npm run dev
```

Abra `http://localhost:5173`. O Vite encaminha as chamadas `/api` para o backend em `localhost:8000`.
