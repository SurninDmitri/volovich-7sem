BEGIN;

DROP PUBLICATION IF EXISTS pub;
CREATE PUBLICATION pub
FOR TABLES IN SCHEMA practice03
WITH (publish_via_partition_root = true);

ALTER TABLE practice03.students REPLICA IDENTITY FULL;

-- Сбрасываем прежний FULL и у родителя, и у недельных партиций.
DO $$
DECLARE
    tbl regclass;
BEGIN
    FOR tbl IN
        SELECT oid::regclass
        FROM pg_class
        WHERE relnamespace = 'practice03'::regnamespace
          AND relkind IN ('r', 'p')
          AND relname <> 'students'
          AND relreplident <> 'd'
    LOOP
        EXECUTE format('ALTER TABLE ONLY %s REPLICA IDENTITY DEFAULT', tbl);
    END LOOP;
END
$$;
COMMIT;
