#!/usr/bin/env bash
# Reverse of pause.sh. RDS takes about 5 minutes to become available again.
set -euo pipefail
export AWS_PROFILE=${AWS_PROFILE:-risklens} AWS_REGION=us-east-1
NAT=$(aws ec2 describe-instances --filters Name=tag:Name,Values=risklens-nat Name=instance-state-name,Values=stopped,stopping --query 'Reservations[].Instances[].InstanceId' --output text)
[ -n "$NAT" ] && aws ec2 start-instances --instance-ids $NAT >/dev/null
aws rds start-db-instance --db-instance-identifier risklens-db >/dev/null 2>&1 || echo "rds: already running or starting"
aws rds wait db-instance-available --db-instance-identifier risklens-db
[ -n "$NAT" ] && aws ec2 wait instance-running --instance-ids $NAT
# daily files fetched while paused were parked under pending/; moving them into prices/ triggers prices-ingest now that RDS is up
BUCKET=risklens-data-$(aws sts get-caller-identity --query Account --output text)
aws s3 mv "s3://$BUCKET/pending/daily/" "s3://$BUCKET/prices/daily/" --recursive --only-show-errors
aws autoscaling update-auto-scaling-group --auto-scaling-group-name risklens-asg --min-size 2 --desired-capacity 2
# the EventBridge schedule targets the AWS price-fetcher, which PSX blocks; the daily fetch runs from the laptop, so it stays off
echo "resumed: NAT, RDS up; ASG scaling to 2 (instances need about 4 minutes to become healthy)"
