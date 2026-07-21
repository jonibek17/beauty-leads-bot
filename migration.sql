-- Migration: Create leads table in Supabase Postgres
create table if not exists leads (
    id serial primary key,
    username text,
    link text unique,
    query text,
    status text default 'new',
    created_at timestamp with time zone default now()
);
