variable "location" {
  type    = string
  default = "australiaeast"
}

variable "prefix" {
  type    = string
  default = "cc"
}

variable "github_repo" {
  type        = string
  description = "GitHub repository as owner/name, trusted for OIDC"
}

variable "foundry_name" { type = string }
variable "foundry_resource_group" { type = string }
variable "openai_endpoint" { type = string }
variable "databricks_host" { type = string }
variable "databricks_http_path" { type = string }
variable "image_tag" { type = string }
variable "allowed_ip" {
  type      = string
  sensitive = true
}
variable "entra_client_id" {
  type        = string
  description = "Client ID of the API app registration"
}