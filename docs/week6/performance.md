# Week 6 query performance

## Before the Week 6 indexes

### Query plan, first run

```text
Sort  (cost=212.20..212.22 rows=9 width=16) (actual time=0.077..0.079 rows=6 loops=1)
  Sort Key: created_at, id
  Sort Method: quicksort  Memory: 25kB
  ->  Bitmap Heap Scan on tickets  (cost=8.44..212.05 rows=9 width=16) (actual time=0.036..0.044 rows=6 loops=1)
        Recheck Cond: ((status)::text = ANY ('{waiting,called}'::text[]))
        Filter: ((service_id = 2) AND ((status)::text = 'waiting'::text))
        Rows Removed by Filter: 46
        Heap Blocks: exact=1
        ->  Bitmap Index Scan on unique_active_ticket_per_user  (cost=0.00..8.44 rows=60 width=0) (actual time=0.015..0.016 rows=79 loops=1)
Planning Time: 1.124 ms
Execution Time: 0.110 ms
```

### What this plan shows

PostgreSQL used the existing `unique_active_ticket_per_user` index. This partial index stores `user_id` values only for tickets with status `waiting` or `called`.

PostgreSQL chose this plan instead of a sequential scan because the index found a small set of active tickets. The plan read one heap block. A sequential scan would check all 200,000 ticket rows. PostgreSQL estimated that the bitmap plan would cost less.

The execution time was **0.110 ms**. This is the baseline for the comparison after the Week 6 indexes.

## After the Week 6 indexes

### Query plan

```text
Sort  (cost=38.50..38.53 rows=9 width=16) (actual time=0.147..0.149 rows=6 loops=1)
  Sort Key: created_at, id
  Sort Method: quicksort  Memory: 25kB
  ->  Bitmap Heap Scan on tickets  (cost=4.21..38.36 rows=9 width=16) (actual time=0.023..0.024 rows=6 loops=1)
        Recheck Cond: ((service_id = 2) AND ((status)::text = 'waiting'::text))
        Heap Blocks: exact=1
        ->  Bitmap Index Scan on ix_tickets_waiting  (cost=0.00..4.21 rows=9 width=0) (actual time=0.009..0.009 rows=6 loops=1)
              Index Cond: (service_id = 2)
Planning Time: 13.648 ms
Execution Time: 1.400 ms
```

### Query plan, second run

```text
Sort  (cost=38.50..38.53 rows=9 width=16) (actual time=0.044..0.045 rows=6 loops=1)
  Sort Key: created_at, id
  Sort Method: quicksort  Memory: 25kB
  ->  Bitmap Heap Scan on tickets  (cost=4.21..38.36 rows=9 width=16) (actual time=0.033..0.036 rows=6 loops=1)
        Recheck Cond: ((service_id = 2) AND ((status)::text = 'waiting'::text))
        Heap Blocks: exact=1
        ->  Bitmap Index Scan on ix_tickets_waiting  (cost=0.00..4.21 rows=9 width=0) (actual time=0.013..0.013 rows=6 loops=1)
              Index Cond: (service_id = 2)
Planning Time: 0.190 ms
Execution Time: 0.081 ms
```

### Query plan, third run

```text
Sort  (cost=38.50..38.53 rows=9 width=16) (actual time=0.057..0.059 rows=6 loops=1)
  Sort Key: created_at, id
  Sort Method: quicksort  Memory: 25kB
  ->  Bitmap Heap Scan on tickets  (cost=4.21..38.36 rows=9 width=16) (actual time=0.041..0.044 rows=6 loops=1)
        Recheck Cond: ((service_id = 2) AND ((status)::text = 'waiting'::text))
        Heap Blocks: exact=1
        ->  Bitmap Index Scan on ix_tickets_waiting  (cost=0.00..4.21 rows=9 width=0) (actual time=0.023..0.024 rows=6 loops=1)
              Index Cond: (service_id = 2)
Planning Time: 0.276 ms
Execution Time: 0.093 ms
```

### Comparison

Before the indexes, PostgreSQL used `unique_active_ticket_per_user`. After the indexes, it used `ix_tickets_waiting`. Both plans returned six rows, read one heap block, and sorted the rows by `created_at` and `id`. The estimated cost fell from `212.20..212.22` to `38.50..38.53`. The baseline took `0.110 ms`. The three runs after the indexes took `1.400 ms`, `0.081 ms`, and `0.093 ms`.

