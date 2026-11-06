variable "frontend_origins" {
  type        = list(string)
  default     = ["http://localhost:5173"]
  description = "Browser origins allowed to PUT to the uploads / data buckets"
}

variable "force_destroy" {
  type        = bool
  default     = false
  description = "Set true (and apply) before teardown so versioned buckets can be deleted"
}
