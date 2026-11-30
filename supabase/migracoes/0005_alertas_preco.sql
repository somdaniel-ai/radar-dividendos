-- Radar de Dividendos — dois tipos novos de alerta: preço duvidoso e preço desatualizado (Fase 7)
-- Colar no Supabase: SQL Editor → New query → colar tudo → Run.
-- Pode ser corrido mais do que uma vez sem estragar nada.
--
-- Só muda a lista de tipos aceites na tabela "alertas". Não lê, não apaga e não muda nenhum
-- alerta que já exista; as regras de segurança (RLS, funções do motor) ficam iguais.
-- Tudo dentro de begin/commit: se algum passo falhar, nada fica mudado.

begin;

alter table public.alertas drop constraint if exists alertas_tipo_check;
alter table public.alertas add constraint alertas_tipo_check
  check (tipo in ('abaixo_justo', 'dividendo_aumento', 'dividendo_corte', 'atrasado',
                  'yield_alto', 'nova_ex', 'vespera_ex', 'falha', 'teste',
                  'preco_duvidoso', 'preco_desatualizado'));

commit;

-- Confirmação: deve aparecer UMA só linha, com os 11 tipos (tipos_aceites = 11).
select conname as regra,
       (select count(*) from regexp_matches(pg_get_constraintdef(oid), '''[a-z_]+''', 'g')) as tipos_aceites,
       pg_get_constraintdef(oid) as definicao
from pg_constraint
where conrelid = 'public.alertas'::regclass
  and contype = 'c'
  and pg_get_constraintdef(oid) ilike '%tipo%';
