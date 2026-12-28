-- Radar de Dividendos — a sua versão das ações em que confirmou um extraordinário (Fase 7)
-- Colar no Supabase: SQL Editor → New query → colar tudo → Run.
-- Pode ser corrido mais do que uma vez sem estragar nada (não apaga linhas nem muda as decisões).
-- Precisa das migrações 0001, 0002 e 0004. Tudo dentro de begin/commit: se algo falhar, nada fica mudado.
--
-- Porquê: antes, uma confirmação sua mudava a pontuação PÚBLICA dessa ação. Agora os dados públicos
-- não usam as decisões da conta; o motor calcula à parte a sua versão e guarda-a aqui.
--
-- Acesso mínimo:
--  * a app (sessão iniciada) só pode LER, e só as linhas da própria conta (RLS). Não cria, não muda, não apaga;
--  * visitantes sem sessão não têm acesso nenhum à tabela;
--  * o motor não acede à tabela: só chama as 2 funções abaixo, com a "chave do motor". Uma devolve o
--    resumo guardado (para comparar com a noite anterior), a outra guarda. Só aceita ações em que a
--    conta tenha uma decisão, e nunca toca na tabela das decisões.

begin;

do $$
begin
  if to_regclass('public.extraordinarios_decisoes') is null or to_regprocedure('privado.dono_motor(text)') is null then
    raise exception 'Falta correr primeiro as migrações 0001, 0002 e 0004';
  end if;
end $$;

create table if not exists public.analises_pessoais (
  user_id uuid not null references auth.users (id) on delete cascade,
  ticker text not null check (length(ticker) between 1 and 40),
  decisoes jsonb not null,   -- as decisões com que foi calculada: [{"data","decisao","valor_extra"}]
  resumo jsonb not null,     -- a ação, como no radar.json
  historico jsonb not null,  -- os dividendos, com a parte extraordinária
  calculado_em timestamptz not null,
  primary key (user_id, ticker)
);

alter table public.analises_pessoais enable row level security;
revoke all on public.analises_pessoais from public, anon, authenticated;
grant select on public.analises_pessoais to authenticated;
drop policy if exists "só ler as minhas linhas" on public.analises_pessoais;
create policy "só ler as minhas linhas" on public.analises_pessoais for select to authenticated
  using (user_id = (select auth.uid()));

-- ——— 1) O que o motor guardou da última vez ———
create or replace function public.analises_motor(chave text)
returns table (ticker text, decisoes jsonb, resumo jsonb)
language plpgsql
stable
security definer
set search_path = ''
as $$
declare dono uuid := privado.dono_motor(chave);
begin
  return query
    select a.ticker, a.decisoes, a.resumo from public.analises_pessoais a
     where a.user_id = dono order by a.ticker;
end $$;

-- ——— 2) Guardar as versões novas ———
-- itens = [{"ticker","decisoes","resumo","historico","calculado_em"}], no máximo 50 de cada vez;
-- manter = tickers que continuam a ter versão própria (as outras linhas saem); null = não apagar nada.
create or replace function public.registar_analises(chave text, itens jsonb, manter text[] default null)
returns integer
language plpgsql
volatile
security definer
set search_path = ''
as $$
declare
  dono uuid := privado.dono_motor(chave);
  n integer;
begin
  if itens is null or jsonb_typeof(itens) <> 'array' or jsonb_array_length(itens) > 50 then
    raise exception 'lista de análises inválida';
  end if;
  insert into public.analises_pessoais as a (user_id, ticker, decisoes, resumo, historico, calculado_em)
  select dono, x.ticker, x.decisoes, x.resumo, x.historico, x.calculado_em
    from jsonb_to_recordset(itens) as x(ticker text, decisoes jsonb, resumo jsonb, historico jsonb, calculado_em timestamptz)
   where exists (select 1 from public.extraordinarios_decisoes d where d.user_id = dono and d.ticker = x.ticker)
  on conflict on constraint analises_pessoais_pkey do update
    set decisoes = excluded.decisoes, resumo = excluded.resumo, historico = excluded.historico,
        calculado_em = excluded.calculado_em;
  get diagnostics n = row_count;
  if manter is not null then
    delete from public.analises_pessoais a where a.user_id = dono and not (a.ticker = any (manter));
  end if;
  return n;
end $$;

-- só o papel "anon" (o motor, com a chave publicável + a chave do motor) pode chamar as funções
revoke all on function public.analises_motor(text) from public, authenticated;
revoke all on function public.registar_analises(text, jsonb, text[]) from public, authenticated;
grant execute on function public.analises_motor(text) to anon;
grant execute on function public.registar_analises(text, jsonb, text[]) to anon;

commit;

-- A API do Supabase passa a conhecer a tabela e as funções novas.
notify pgrst, 'reload schema';

-- Confirmação (só lê): deve aparecer UMA linha, com "certo" em todas as colunas.
select
  case when (select relrowsecurity from pg_class where oid = 'public.analises_pessoais'::regclass)
       then 'certo' else 'ERRADO' end as so_as_minhas_linhas,
  case when has_table_privilege('authenticated', 'public.analises_pessoais', 'select')
        and not has_table_privilege('authenticated', 'public.analises_pessoais', 'insert, update, delete, truncate')
       then 'certo' else 'ERRADO' end as app_so_le,
  case when not has_table_privilege('anon', 'public.analises_pessoais', 'select, insert, update, delete, truncate')
       then 'certo' else 'ERRADO' end as visitante_sem_acesso,
  case when has_function_privilege('anon', 'public.analises_motor(text)', 'execute')
        and has_function_privilege('anon', 'public.registar_analises(text, jsonb, text[])', 'execute')
        and not has_function_privilege('authenticated', 'public.registar_analises(text, jsonb, text[])', 'execute')
        and not has_function_privilege('authenticated', 'public.analises_motor(text)', 'execute')
       then 'certo' else 'ERRADO' end as funcoes_so_do_motor;
