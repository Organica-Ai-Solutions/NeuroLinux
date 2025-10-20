-- Initialize NeuroLinux databases
-- This script creates the necessary databases and users for NeuroLinux components

-- Create NeuroHub database and user
CREATE USER neurohub WITH PASSWORD 'neurohub';
CREATE DATABASE neurohub;
GRANT ALL PRIVILEGES ON DATABASE neurohub TO neurohub;

-- Create NeuroStore database and user
CREATE USER neurostore WITH PASSWORD 'neurostore';
CREATE DATABASE neurostore;
GRANT ALL PRIVILEGES ON DATABASE neurostore TO neurostore;

-- Connect to NeuroHub database to set up schema
\c neurohub

-- Enable necessary extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pg_trgm";

-- Create NeuroHub schema
CREATE SCHEMA IF NOT EXISTS neurohub;
GRANT ALL ON SCHEMA neurohub TO neurohub;
ALTER USER neurohub SET search_path TO neurohub, public;

-- Connect to NeuroStore database to set up schema
\c neurostore

-- Enable necessary extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pg_trgm";

-- Create NeuroStore schema
CREATE SCHEMA IF NOT EXISTS neurostore;
GRANT ALL ON SCHEMA neurostore TO neurostore;
ALTER USER neurostore SET search_path TO neurostore, public;
