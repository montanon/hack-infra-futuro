-- Runs once, on a fresh volume, after the image's 10_postgis.sh. Tests and make check-migrations use it.
CREATE DATABASE hif_test;
\connect hif_test
CREATE EXTENSION IF NOT EXISTS postgis;
