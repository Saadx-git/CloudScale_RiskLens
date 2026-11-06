#!/usr/bin/env bash
# Sync frontend/dist to the frontend bucket and invalidate CloudFront. config.json is owned by Terraform.
set -euo pipefail
export AWS_PROFILE=${AWS_PROFILE:-risklens} AWS_REGION=us-east-1
ACCT=$(aws sts get-caller-identity --query Account --output text)
aws s3 sync "$(dirname "$0")/../frontend/dist/" "s3://risklens-frontend-$ACCT/" --delete --exclude config.json --only-show-errors
DIST=$(aws cloudfront list-distributions --query "DistributionList.Items[?Comment=='risklens'].Id|[0]" --output text)
aws cloudfront create-invalidation --distribution-id "$DIST" --paths "/*" --query Invalidation.Id --output text
