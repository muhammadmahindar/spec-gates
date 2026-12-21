resource "terraform_data" "baseline" {
  input = "keep"
}

output "base_name" {
  value = terraform_data.baseline.input
}
