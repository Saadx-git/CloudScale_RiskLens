resource "aws_scheduler_schedule" "price_fetch" {
  name                = "risklens-price-fetch"
  description         = "18:00 PKT Mon-Fri: scrape PSX Market Watch"
  schedule_expression = "cron(0 13 ? * MON-FRI *)"
  state               = var.enabled ? "ENABLED" : "DISABLED"

  flexible_time_window { mode = "OFF" }

  lifecycle {
    ignore_changes = [state] # make pause/resume toggles this outside Terraform
  }

  target {
    arn      = var.fetcher_arn
    role_arn = var.role_arn
    input    = "{}"
    retry_policy {
      maximum_retry_attempts       = 2
      maximum_event_age_in_seconds = 3600
    }
  }
}
