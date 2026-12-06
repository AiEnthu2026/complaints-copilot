output "acr_name" {
  value = azurerm_container_registry.acr.name
}

output "ci_client_id" {
  value = azurerm_user_assigned_identity.ci.client_id
}