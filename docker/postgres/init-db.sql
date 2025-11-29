-- Create neurohub database and user
CREATE DATABASE neurohub;
CREATE USER neurohub WITH PASSWORD 'neurohub_db_password';
GRANT ALL PRIVILEGES ON DATABASE neurohub TO neurohub;

-- Create neurostore database and user
CREATE DATABASE neurostore;
CREATE USER neurostore WITH PASSWORD 'neurostore_db_password';
GRANT ALL PRIVILEGES ON DATABASE neurostore TO neurostore;