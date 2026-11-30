-- Run in a SQL editor after uploading build/sections/databricks/sections.jsonl to a volume:
--   databricks fs cp build/sections/databricks/sections.jsonl dbfs:/Volumes/workspace/harbor_rag/docs/
CREATE SCHEMA IF NOT EXISTS workspace.harbor_rag;
CREATE VOLUME IF NOT EXISTS workspace.harbor_rag.docs;
CREATE OR REPLACE TABLE workspace.harbor_rag.policy_sections
  TBLPROPERTIES (delta.enableChangeDataFeed = true)
AS SELECT source_id, title, text, uri
FROM read_files('/Volumes/workspace/harbor_rag/docs/sections.jsonl', format => 'json');
