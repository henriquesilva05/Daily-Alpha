# Daily Alpha — como funciona o site

Notícias da bolsa explicadas para quem começa a investir, com portfólio gratuito, simuladores e glossário.
Site: https://www.dailyalpha.pt · Instagram: @dailyalpha.app

> **Nunca** escrevas chaves secretas (`sb_secret_...`, Twelve Data, Alpha Vantage, Finnhub, Anthropic, Instagram) no código, no GitHub ou numa conversa. Ficam só nas Environment Variables da Vercel.

---

## 1. Peças do sistema

| Peça | Onde está | Para que serve |
|---|---|---|
| Código | GitHub `henriquesilva05/Daily-Alpha` | Tudo o que está neste repositório |
| Alojamento | Vercel, projeto `daily-alpha` | Publica o site a cada alteração no ramo `main` |
| Base de dados e contas | Supabase, projeto `mdxcvflzskqetvtprhew` (Irlanda) | Contas, portfólios, alertas, notícias do dia, cache de preços |
| Domínio | Amen, `dailyalpha.pt` | Aponta para a Vercel |
| Notícias diárias | Tarefa agendada do Claude (todas as manhãs) | Escreve as notícias do dia e guarda-as no Supabase (`site_content`, chave `news`) |

## 2. Ficheiros

| Ficheiro | Para que serve |
|---|---|
| `index.html` | A app: notícias, portfólio, pesquisa, simuladores, aprender, perfil. Versão portuguesa e inglesa no mesmo ficheiro (`window.DA_LANG`) |
| `corretoras/index.html` | Página "Que corretora escolher em Portugal?" (estática) |
| `privacidade.html` | Política de privacidade |
| `sw.js`, `site.webmanifest`, ícones | App instalável no telemóvel e notificações |
| `robots.txt`, `sitemap.xml`, `sitemap-principal.xml` | SEO. `sitemap.xml` é um índice que aponta para o principal e para o das notícias (gerado) |
| `vercel.json` | Cabeçalhos de segurança e os endereços das páginas geradas |
| `supabase/schema.sql` | Tabelas, regras de segurança (RLS) e tarefas automáticas |
| `supabase/backups.sql` | Cópias de segurança automáticas (ver secção 6) |

### Funções do servidor (`api/`)

| Ficheiro | Endereço | O que faz |
|---|---|---|
| `paginas.py` | `/noticias/`, `/acoes/`, `/glossario/`, `/en/...`, `/sitemap-noticias.xml` | Cria na hora as páginas de cada dia de notícias, das empresas e do glossário, a partir das notícias guardadas no Supabase. É a fonte destas páginas: muda-se aqui |
| `news.js` | `/api/news` | Entrega as notícias à app (com cache de 2 minutos) |
| `market.js` | `/api/market` | Intermediário dos dados de mercado: esconde as chaves e partilha a cache |
| `explain.js` | `/api/explain` | "Explica-me este ativo" com IA, só com sessão iniciada e com limite diário |
| `alerts.js` | `/api/alerts` | Alertas de preço, alertas de dividendos e notificação diária das notícias |
| `media.js` | `/api/media` | Fotos das notícias (Pixabay, guardadas no Supabase Storage, bucket `news-img`) e logótipos. `?action=news` escolhe as fotos do dia |
| `ig.js` | `/api/ig` | Publica no Instagram às 9:45 de Lisboa. A partir de 1/1/2027 o post do feed é um carrossel (`IG_CAROUSEL_FROM`). `?action=carousel_test` cria o carrossel sem publicar |
| `igcarousel.js` | `/api/igcarousel` | Desenha os slides do carrossel (`?d=AAAA-MM-DD&s=0..5`, `&info=1` mostra as notícias escolhidas) |
| `igpost.js` | `/api/igpost` | Desenha a imagem do post do Instagram |
| `delete-account.js` | `/api/delete-account` | Apaga a conta da própria pessoa |

`lib/` tem o código partilhado: `finnhub.js` (cotações dos EUA), `yahoo.js` (cotações europeias e dividendos) e `igpost.js`.

### Dados de mercado

- **Twelve Data:** pesquisa, gráficos, fundamentais, câmbios.
- **Finnhub:** cotações das ações americanas e setor/país das empresas (se existir `FINNHUB_API_KEY`; se falhar, volta à Twelve Data).
- **Yahoo Finance:** cotações de Lisboa e da Europa e histórico de dividendos. É um endereço não oficial, sem acordo: pode deixar de funcionar sem aviso.
- **Alpha Vantage:** dados fundamentais de reserva.

**Só preços de fecho:** `lib/closing.js` faz com que o site mostre sempre o fecho da última sessão terminada (nunca o preço ao minuto), nas cotações, nos gráficos e nos alertas. As horas de fecho de cada bolsa estão nesse ficheiro.

Atenção: os planos gratuitos destes fornecedores são para uso pessoal. Antes de pôr publicidade, afiliados ou planos pagos no site, é preciso um plano com licença para mostrar dados ao público.

## 3. Base de dados (Supabase)

| Tabela | Conteúdo | Quem acede |
|---|---|---|
| `portfolios` | Um registo por utilizador com todo o portfólio (`data` em JSON: transações, portfólios, favoritos, preferências, objetivos) | Só o próprio utilizador |
| `price_alerts` | Alertas de preço (máximo 20 ativos por pessoa) | Só o próprio utilizador |
| `push_subs` | Telemóveis/navegadores com notificações ligadas | Só o próprio utilizador |
| `news_subs` | Notificação diária das notícias (sem conta) | Só o servidor |
| `site_content` | Notícias do site (chave `news`) | Leitura pública |
| `news_images` | Fotos já escolhidas (para não repetir) | Só o servidor |
| `market_cache`, `alert_runs`, `div_alerts_sent`, `ig_posts`, `ai_usage` | Uso interno | Só o servidor |
| `backup.snapshots` | Cópias de segurança | Só o servidor (schema `backup` fechado à API) |

Fotos de perfil: bucket `avatars` (cada pessoa só mexe na sua pasta, até 1 MB).

### Tarefas automáticas (pg_cron)

| Nome | Quando (UTC) | O que faz |
|---|---|---|
| `daily-alpha-alertas` | de 20 em 20 min, 7h–21h, dias úteis | Verifica os alertas de preço |
| `daily-alpha-noticias-push` | de 10 em 10 min, 8h–11h | Envia a notificação das notícias (uma vez por dia) |
| `daily-alpha-instagram` | de 5 em 5 min, 8h–11h | Publica no Instagram (uma vez por dia) |
| `daily-alpha-dividendos` | 16:05 e 17:05 | Avisa de dividendos das ações em carteira |
| `daily-alpha-fotos` | de 15 em 15 min, 8h–12h | Põe uma foto em cada notícia nova |
| `daily-alpha-backup-diario` | 3:30, segunda a sábado | Cópia de segurança diária |
| `daily-alpha-backup-semanal` | 3:30, domingo | Cópia de segurança semanal |

## 4. Variáveis de ambiente (Vercel)

Só os nomes. Os valores ficam na Vercel → projeto → Settings → Environment Variables.

| Nome | Obrigatória | Para quê |
|---|---|---|
| `SUPABASE_URL` | sim | Endereço do projeto Supabase |
| `SUPABASE_ANON_KEY` | sim | Chave pública (`sb_publishable_...`) |
| `SUPABASE_SERVICE_ROLE_KEY` | sim | Chave secreta (`sb_secret_...`). Também gera a chave das notificações |
| `TWELVE_DATA_API_KEY` | sim | Dados de mercado |
| `ALPHA_VANTAGE_API_KEY` | não | Fundamentais de reserva |
| `FINNHUB_API_KEY` | não | Cotações dos EUA e setor/país |
| `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL` | não | "Explica-me este ativo" |
| `AI_DAILY_LIMIT` | não | Explicações por pessoa por dia (por defeito 10) |
| `PIXABAY_API_KEY` | não | Fotos das notícias |
| `IG_TOKEN`, `IG_USER_ID` | não | Publicação no Instagram |
| `IG_PUBLISH` | não | O que publicar no Instagram (por defeito só o post do feed) |

## 5. Fazer uma alteração

1. Muda os ficheiros e faz commit no ramo `main`. A Vercel publica sozinha em cerca de 1 minuto.
2. Em Vercel → Deployments, confirma que o último está **Ready**. Se algo correr mal, **Instant Rollback** volta à versão anterior.
3. O código da app em `index.html` existe para as duas línguas: confirma sempre a versão portuguesa e a inglesa.
4. Páginas de notícias, empresas e glossário: muda-se em `api/paginas.py`.
5. Nova página estática: cria a pasta (ex.: `corretoras/index.html`) e acrescenta o endereço a `sitemap-principal.xml`.

## 6. Cópias de segurança

- Todas as noites às 3:30 (UTC) o Supabase guarda uma cópia das contas, portfólios, alertas e notificações em `backup.snapshots`. Ficam as últimas 14 diárias e 12 semanais.
- **Ver as cópias** (Supabase → SQL Editor):
  ```sql
  select id, kind, taken_at, n_users, n_portfolios, n_alerts from backup.snapshots order by taken_at desc;
  ```
- **Repor o portfólio de uma pessoa** (guarda primeiro uma cópia do estado atual):
  ```sql
  select backup.restore_portfolio(<id da cópia>, '<user_id>');
  ```
- **Fazer uma cópia agora:** `select backup.take_snapshot('manual');`
- As cópias ficam dentro do mesmo projeto: protegem contra erros e apagões de dados, não contra a perda do projeto inteiro. Para uma cópia fora, descarrega de vez em quando o resultado de `select data from backup.snapshots order by taken_at desc limit 1;` e guarda-o num sítio privado (tem emails: nunca no GitHub).

## 7. Montar tudo de raiz (se for preciso)

1. **Supabase:** cria o projeto, corre `supabase/schema.sql` e depois `supabase/backups.sql` no SQL Editor. Em Authentication → URL Configuration, põe `https://www.dailyalpha.pt` em Site URL.
2. **Vercel:** importa o repositório (Framework Preset: Other) e acrescenta as variáveis da secção 4.
3. **Domínio:** na Vercel → Domains acrescenta `dailyalpha.pt` e `www.dailyalpha.pt` e copia os registos DNS indicados para a Amen.
4. **Google Search Console:** acrescenta o `sitemap.xml`.
