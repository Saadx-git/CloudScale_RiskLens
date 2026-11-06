#!/usr/bin/env bash
# Stop the billable idle-time resources: app servers, RDS, NAT instance, daily schedule.
# The ALB and public IPv4 addresses still bill (about $0.03/hour); Terraform state is untouched.
set -euo pipefail
export AWS_PROFILE=${AWS_PROFILE:-risklens} AWS_REGION=us-east-1
python3 "$(dirname "$0")/schedule_state.py" DISABLED
aws autoscaling update-auto-scaling-group --auto-scaling-group-name risklens-asg --min-size 0 --desired-capacity 0
aws rds stop-db-instance --db-instance-identifier risklens-db >/dev/null 2>&1 || echo "rds: already stopped or stopping"
NAT=$(aws ec2 describe-instances --filters Name=tag:Name,Values=risklens-nat Name=instance-state-name,Values=running,pending --query 'Reservations[].Instances[].InstanceId' --output text)
[ -n "$NAT" ] && aws ec2 stop-instances --instance-ids $NAT >/dev/null
echo "paused: ASG 0, RDS stopping, NAT stopping, schedule disabled"
