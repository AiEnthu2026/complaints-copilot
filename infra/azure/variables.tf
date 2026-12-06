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