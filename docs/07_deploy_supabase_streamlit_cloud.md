# Guia de Deploy em Nuvem — Supabase (PostgreSQL 17) + Streamlit Community Cloud (Modo B)

Este guia documenta a arquitetura **Dual Backend (SQLite + PostgreSQL)** do **ScientiaGraph** para trabalho colaborativo simultâneo do grupo do **PBL 3 (PPGCI/UFES)** sem perda de reprodutibilidade nem risco de corrupção de arquivos.

---

## 1. Projeto Supabase já Provisionado (via MCP)

- **Projeto:** `ScientiaGraph`
- **Project Ref / ID:** `uymjtehaemyvvqzxbgoi`
- **Região:** `sa-east-1` (São Paulo, Brasil) — Plano Gratuito (500 MB)
- **Painel:** https://supabase.com/dashboard/project/uymjtehaemyvvqzxbgoi
- **Schema aplicado (`scientiagraph_initial_schema`):** todas as **29 tabelas** (`Bronze`, `Silver`, `Curadoria`, `Caches` e `Gold`), índices de chaves estrangeiras e **Row-Level Security (RLS) habilitado** com revogação de acesso público `anon`/`authenticated` (verificado pelos Security Advisors do Supabase).

---

## 2. Obter a `DATABASE_URL` e Migrar os 17 Periódicos (~128 MB)

1. Acesse o painel do projeto no Supabase → **Connect** (topo da tela) → aba **Connection String** → **Session Pooler** (porta `5432`, compatível com IPv4 no Windows e no Streamlit Cloud).
   *(Se precisar definir ou redefinir a senha do banco, vá em **Project Settings → Database → Database password → Reset database password**).*
2. Copie a URI no formato:
   ```text
   postgresql://postgres.uymjtehaemyvvqzxbgoi:<SUA_SENHA>@aws-0-sa-east-1.pooler.supabase.com:5432/postgres?sslmode=require
   ```
3. No PowerShell, a partir da pasta `c:\Users\Abe Froman\auditor-minutas\scientiagraph`, execute a migração completa (usa `COPY FROM STDIN` do `psycopg` v3 — leva cerca de 30–60 segundos):
   ```powershell
   $env:PYTHONPATH="src"
   .\.venv\Scripts\python.exe -m scientiagraph.cli migrate-sqlite-to-postgres `
     --sqlite "data/scientiagraph.db" `
     --pg-url "postgresql://postgres.uymjtehaemyvvqzxbgoi:<SUA_SENHA>@aws-0-sa-east-1.pooler.supabase.com:5432/postgres?sslmode=require"
   ```
   *(Dica: se desejar economizar ainda mais espaço na nuvem — reduzindo de ~128 MB para ~25 MB — acrescente `--skip-bronze-raw` para manter a tabela `bronze_registro_bruto` apenas no SQLite local.)*

---

## 3. Executar Localmente Conectado ao Supabase (Modo A)

Crie o arquivo local `.streamlit/secrets.toml` (já protegido no `.gitignore`, nunca enviado ao Git):

```toml
SCIENTIAGRAPH_DATABASE_URL = "postgresql://postgres.uymjtehaemyvvqzxbgoi:<SUA_SENHA>@aws-0-sa-east-1.pooler.supabase.com:5432/postgres?sslmode=require"
# Opcional no modo local:
# SCIENTIAGRAPH_APP_PASSWORD = "senha-do-grupo-pbl3"
```

E inicie normalmente:
```powershell
$env:PYTHONPATH="src"
.\.venv\Scripts\streamlit.exe run src\scientiagraph\ui\app.py
```

A barra lateral exibirá **`Backend: PostgreSQL (Supabase)`** e o campo **Revisor ativo** para identificar quem gravou cada decisão em `decisao_curadoria`.

---

## 4. Publicar no Streamlit Community Cloud (Modo B — Acesso Web com Senha)

1. Suba o repositório `scientiagraph/` para um repositório **privado** (ou público) no GitHub *(verifique que `data/`, `.env` e `.streamlit/secrets.toml` estão no `.gitignore`)*.
2. Acesse https://share.streamlit.io → **Create app** → aponte para:
   - **Repository:** seu repositório `scientiagraph`
   - **Main file path:** `src/scientiagraph/ui/app.py`
   - **Python version:** `3.12` ou `3.13` (as dependências estão em `requirements.txt`).
3. Em **Advanced settings → Secrets**, cole:
   ```toml
   SCIENTIAGRAPH_DATABASE_URL = "postgresql://postgres.uymjtehaemyvvqzxbgoi:<SUA_SENHA>@aws-0-sa-east-1.pooler.supabase.com:5432/postgres?sslmode=require"
   SCIENTIAGRAPH_APP_PASSWORD = "defina-uma-senha-forte-para-o-grupo"
   ```
4. Clique em **Deploy**. Todos os colegas acessam pelo navegador, informam o **nome de revisor** e a **senha do grupo**, e curam simultaneamente em tempo real!

---

## 5. Congelamento Reprodutível ao Final do PBL 3 (Bloco VI)

Quando o grupo concluir a curadoria em nuvem, baixe o snapshot consolidado completo para um único arquivo SQLite local arquivável junto ao manuscrito:

```powershell
$env:PYTHONPATH="src"
.\.venv\Scripts\python.exe -m scientiagraph.cli export-postgres-to-sqlite `
  --pg-url "postgresql://postgres.uymjtehaemyvvqzxbgoi:<SUA_SENHA>@aws-0-sa-east-1.pooler.supabase.com:5432/postgres?sslmode=require" `
  --sqlite-out "data/scientiagraph_consolidado_pbl3.db"
```
