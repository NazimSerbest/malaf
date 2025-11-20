-- SQLite Performance Optimization Script for Malaf
-- Run these commands to optimize your SQLite database for your workload

-- 1. Enable Write-Ahead Logging (WAL) for better concurrency
PRAGMA journal_mode=WAL;

-- 2. Set synchronous mode to NORMAL for better write performance
-- (Balances performance vs durability - good for your use case)
PRAGMA synchronous=NORMAL;

-- 3. Increase cache size to 2MB (adjust based on available RAM)
-- Negative value means kilobytes
PRAGMA cache_size=-2000;

-- 4. Store temporary tables in memory for faster operations
PRAGMA temp_store=MEMORY;

-- 5. Optimize for your read-heavy workload
PRAGMA mmap_size=268435456;  -- 256MB memory-mapped I/O

-- 6. Enable query planner optimizations
PRAGMA optimize;

-- 7. Set page size to 4KB (good for most workloads)
PRAGMA page_size=4096;

-- 8. Increase the number of pages in the cache
PRAGMA cache_size=-2000;

-- 9. Enable automatic vacuum (optional - can be resource intensive)
-- PRAGMA auto_vacuum=INCREMENTAL;

-- 10. Analyze tables for better query planning
ANALYZE;

-- Verify current settings
SELECT * FROM pragma_journal_mode;
SELECT * FROM pragma_synchronous;
SELECT * FROM pragma_cache_size;
SELECT * FROM pragma_temp_store;
SELECT * FROM pragma_mmap_size;
