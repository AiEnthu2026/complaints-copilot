output "acr_name" {
  value = azurerm_container_registry.acr.name
}

output "ci_client_id" {
  value = azurerm_user_assigned_identity.ci.client_id
}

output "api_url" {
  value = "https://${azurerm_container_app.api.ingress[0].fqdn}"
}

output "key_vault_name" {
  value = azurerm_key_vault.app.name
}