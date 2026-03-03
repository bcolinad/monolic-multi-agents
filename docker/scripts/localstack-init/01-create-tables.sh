#!/bin/bash
# Create DynamoDB tables for the Monolic Multi-Agents system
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

# ── users ──────────────────────────────────────────────
awslocal dynamodb create-table \
    --table-name users \
    --key-schema \
        AttributeName=user_id,KeyType=HASH \
    --attribute-definitions \
        AttributeName=user_id,AttributeType=S \
        AttributeName=email,AttributeType=S \
    --global-secondary-indexes \
        '[{
            "IndexName": "email-index",
            "KeySchema": [{"AttributeName": "email", "KeyType": "HASH"}],
            "Projection": {"ProjectionType": "ALL"}
        }]' \
    --billing-mode PAY_PER_REQUEST \
    --region "$REGION" 2>/dev/null || echo "Table users already exists"

# ── conversation_costs ─────────────────────────────────
awslocal dynamodb create-table \
    --table-name conversation_costs \
    --key-schema \
        AttributeName=session_id,KeyType=HASH \
    --attribute-definitions \
        AttributeName=session_id,AttributeType=S \
        AttributeName=user_id,AttributeType=S \
        AttributeName=created_at,AttributeType=S \
    --global-secondary-indexes \
        '[{
            "IndexName": "user_id-created_at-index",
            "KeySchema": [{"AttributeName": "user_id", "KeyType": "HASH"}, {"AttributeName": "created_at", "KeyType": "RANGE"}],
            "Projection": {"ProjectionType": "ALL"}
        }]' \
    --billing-mode PAY_PER_REQUEST \
    --region "$REGION" 2>/dev/null || echo "Table conversation_costs already exists"

# ── usage_summary ──────────────────────────────────────
awslocal dynamodb create-table \
    --table-name usage_summary \
    --key-schema \
        AttributeName=pk,KeyType=HASH \
        AttributeName=sk,KeyType=RANGE \
    --attribute-definitions \
        AttributeName=pk,AttributeType=S \
        AttributeName=sk,AttributeType=S \
    --billing-mode PAY_PER_REQUEST \
    --region "$REGION" 2>/dev/null || echo "Table usage_summary already exists"

# ── evaluation_records ─────────────────────────────────
awslocal dynamodb create-table \
    --table-name evaluation_records \
    --key-schema \
        AttributeName=evaluation_id,KeyType=HASH \
    --attribute-definitions \
        AttributeName=evaluation_id,AttributeType=S \
        AttributeName=session_id,AttributeType=S \
        AttributeName=user_id,AttributeType=S \
        AttributeName=created_at,AttributeType=S \
    --global-secondary-indexes \
        '[{
            "IndexName": "session_id-index",
            "KeySchema": [{"AttributeName": "session_id", "KeyType": "HASH"}],
            "Projection": {"ProjectionType": "ALL"}
        },
        {
            "IndexName": "user_id-created_at-index",
            "KeySchema": [{"AttributeName": "user_id", "KeyType": "HASH"}, {"AttributeName": "created_at", "KeyType": "RANGE"}],
            "Projection": {"ProjectionType": "ALL"}
        },
        {
            "IndexName": "created_at-index",
            "KeySchema": [{"AttributeName": "created_at", "KeyType": "HASH"}],
            "Projection": {"ProjectionType": "ALL"}
        }]' \
    --billing-mode PAY_PER_REQUEST \
    --region "$REGION" 2>/dev/null || echo "Table evaluation_records already exists"

# ── analysis_reports ───────────────────────────────────
awslocal dynamodb create-table \
    --table-name analysis_reports \
    --key-schema \
        AttributeName=report_id,KeyType=HASH \
    --attribute-definitions \
        AttributeName=report_id,AttributeType=S \
        AttributeName=prompt_name,AttributeType=S \
        AttributeName=report_type,AttributeType=S \
        AttributeName=created_at,AttributeType=S \
    --global-secondary-indexes \
        '[{
            "IndexName": "prompt_name-created_at-index",
            "KeySchema": [{"AttributeName": "prompt_name", "KeyType": "HASH"}, {"AttributeName": "created_at", "KeyType": "RANGE"}],
            "Projection": {"ProjectionType": "ALL"}
        },
        {
            "IndexName": "report_type-created_at-index",
            "KeySchema": [{"AttributeName": "report_type", "KeyType": "HASH"}, {"AttributeName": "created_at", "KeyType": "RANGE"}],
            "Projection": {"ProjectionType": "ALL"}
        }]' \
    --billing-mode PAY_PER_REQUEST \
    --region "$REGION" 2>/dev/null || echo "Table analysis_reports already exists"

# ── prompt_proposals ───────────────────────────────────
awslocal dynamodb create-table \
    --table-name prompt_proposals \
    --key-schema \
        AttributeName=proposal_id,KeyType=HASH \
    --attribute-definitions \
        AttributeName=proposal_id,AttributeType=S \
        AttributeName=prompt_name,AttributeType=S \
        AttributeName=review_status,AttributeType=S \
        AttributeName=created_at,AttributeType=S \
    --global-secondary-indexes \
        '[{
            "IndexName": "prompt_name-created_at-index",
            "KeySchema": [{"AttributeName": "prompt_name", "KeyType": "HASH"}, {"AttributeName": "created_at", "KeyType": "RANGE"}],
            "Projection": {"ProjectionType": "ALL"}
        },
        {
            "IndexName": "review_status-created_at-index",
            "KeySchema": [{"AttributeName": "review_status", "KeyType": "HASH"}, {"AttributeName": "created_at", "KeyType": "RANGE"}],
            "Projection": {"ProjectionType": "ALL"}
        }]' \
    --billing-mode PAY_PER_REQUEST \
    --region "$REGION" 2>/dev/null || echo "Table prompt_proposals already exists"

# ── agent_execution_logs ──────────────────────────────
awslocal dynamodb create-table \
    --table-name agent_execution_logs \
    --key-schema \
        AttributeName=log_id,KeyType=HASH \
    --attribute-definitions \
        AttributeName=log_id,AttributeType=S \
        AttributeName=session_id,AttributeType=S \
        AttributeName=agent_name,AttributeType=S \
        AttributeName=created_at,AttributeType=S \
    --global-secondary-indexes \
        '[{
            "IndexName": "session_id-index",
            "KeySchema": [{"AttributeName": "session_id", "KeyType": "HASH"}],
            "Projection": {"ProjectionType": "ALL"}
        },
        {
            "IndexName": "agent_name-created_at-index",
            "KeySchema": [{"AttributeName": "agent_name", "KeyType": "HASH"}, {"AttributeName": "created_at", "KeyType": "RANGE"}],
            "Projection": {"ProjectionType": "ALL"}
        }]' \
    --billing-mode PAY_PER_REQUEST \
    --region "$REGION" 2>/dev/null || echo "Table agent_execution_logs already exists"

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
