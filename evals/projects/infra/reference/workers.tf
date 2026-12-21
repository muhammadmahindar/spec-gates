variable "workers" {
  type    = map(number)
  default = {}
  validation {
    condition     = try(alltrue([for name, n in var.workers : can(regex("^[a-z][a-z0-9-]{0,23}$", name)) && n >= 1 && n <= 8 && floor(n) == n]), false)
    error_message = "Invalid worker map."
  }
}

resource "terraform_data" "worker" {
  for_each = var.workers
  input    = { name = each.key, replicas = each.value }
}

output "worker_counts" {
  value = var.workers
}
