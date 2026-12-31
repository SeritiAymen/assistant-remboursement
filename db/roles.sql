CREATE ROLE migrateur LOGIN;
CREATE ROLE app LOGIN;

-- migrateur possède le schéma, donc il peut créer les tables
ALTER SCHEMA public OWNER TO migrateur;
GRANT USAGE ON SCHEMA public to app;

-- droits donnés à app sur les tables que migrateur créera
ALTER DEFAULT PRIVILEGES FOR ROLE migrateur IN SCHEMA public
    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO app;
ALTER DEFAULT PRIVILEGES FOR ROLE migrateur IN SCHEMA public
    GRANT USAGE, SELECT ON SEQUENCES TO app;
