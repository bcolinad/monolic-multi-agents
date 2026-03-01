#!/bin/bash
# Create DynamoDB tables for the Research Analyst Agent
# This script runs automatically when LocalStack starts.

set -euo pipefail

ENDPOINT="http://localhost:4566"
REGION="us-east-1"

echo "Creating DynamoDB tables..."

# ── agent_sessions ────────────────────────────────────
awslocal dynamodb create-table \
    --table-name agent_sessions \
    --key-schema \
        AttributeName=session_id,KeyType=HASH \
    --attribute-definitions \
        AttributeName=session_id,AttributeType=S \
        AttributeName=user_id,AttributeType=S \
        AttributeName=created_at,AttributeType=S \
    --global-secondary-indexes \
        '[{
            "IndexName": "user_id-index",
            "KeySchema": [{"AttributeName": "user_id", "KeyType": "HASH"}, {"AttributeName": "created_at", "KeyType": "RANGE"}],
            "Projection": {"ProjectionType": "ALL"}
        }]' \
    --billing-mode PAY_PER_REQUEST \
    --region "$REGION" 2>/dev/null || echo "Table agent_sessions already exists"

# ── langgraph_checkpoints ─────────────────────────────
awslocal dynamodb create-table \
    --table-name langgraph_checkpoints \
    --key-schema \
        AttributeName=thread_id,KeyType=HASH \
        AttributeName=checkpoint_id,KeyType=RANGE \
    --attribute-definitions \
        AttributeName=thread_id,AttributeType=S \
        AttributeName=checkpoint_id,AttributeType=S \
    --billing-mode PAY_PER_REQUEST \
    --region "$REGION" 2>/dev/null || echo "Table langgraph_checkpoints already exists"

# ── langgraph_checkpoint_writes ───────────────────────
awslocal dynamodb create-table \
    --table-name langgraph_checkpoint_writes \
    --key-schema \
        AttributeName=thread_id,KeyType=HASH \
        AttributeName=write_id,KeyType=RANGE \
    --attribute-definitions \
        AttributeName=thread_id,AttributeType=S \
        AttributeName=write_id,AttributeType=S \
    --billing-mode PAY_PER_REQUEST \
    --region "$REGION" 2>/dev/null || echo "Table langgraph_checkpoint_writes already exists"

# ── memory_store ──────────────────────────────────────
awslocal dynamodb create-table \
    --table-name memory_store \
    --key-schema \
        AttributeName=namespace,KeyType=HASH \
        AttributeName=key,KeyType=RANGE \
    --attribute-definitions \
        AttributeName=namespace,AttributeType=S \
        AttributeName=key,AttributeType=S \
    --billing-mode PAY_PER_REQUEST \
    --region "$REGION" 2>/dev/null || echo "Table memory_store already exists"

echo "All DynamoDB tables created successfully."

# ── Create OpenSearch index ───────────────────────────
echo "Waiting for OpenSearch to be ready..."
for i in $(seq 1 30); do
    if curl -sf http://opensearch:9200/_cluster/health > /dev/null 2>&1; then
        echo "OpenSearch is ready."
        break
    fi
    echo "Waiting for OpenSearch... ($i/30)"
    sleep 2
done

curl -sf -X PUT "http://opensearch:9200/knowledge_base" \
    -H "Content-Type: application/json" \
    -d '{
        "settings": {
            "index": {
                "knn": true,
                "number_of_shards": 1,
                "number_of_replicas": 0
            }
        },
        "mappings": {
            "properties": {
                "text": {"type": "text"},
                "vector_field": {
                    "type": "knn_vector",
                    "dimension": 1024,
                    "method": {
                        "name": "hnsw",
                        "space_type": "l2",
                        "engine": "nmslib"
                    }
                },
                "metadata": {"type": "object"}
            }
        }
    }' 2>/dev/null || echo "Index knowledge_base already exists"

echo "Infrastructure initialization complete."
