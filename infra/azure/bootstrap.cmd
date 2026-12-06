@echo off
setlocal
if "%~1"=="" (echo usage: bootstrap.cmd ^<storage-account-name^> & exit /b 1)
set RG=rg-cc-tfstate
set SA=%~1
set LOC=australiaeast

call az group create -n %RG% -l %LOC% -o none || exit /b 1
call az storage account create -n %SA% -g %RG% -l %LOC% --sku Standard_LRS --min-tls-version TLS1_2 --allow-blob-public-access false -o none || exit /b 1
for /f "delims=" %%i in ('az storage account show -n %SA% -g %RG% --query id -o tsv') do set SA_ID=%%i
if "%SA_ID%"=="" (echo could not read the storage account id & exit /b 1)
for /f "delims=" %%i in ('az ad signed-in-user show --query id -o tsv') do set ME=%%i
if "%ME%"=="" (echo could not read the signed-in user; run az login & exit /b 1)
call az role assignment create --role "Storage Blob Data Contributor" --assignee-object-id %ME% --assignee-principal-type User --scope %SA_ID% -o none
call az storage container create -n tfstate --account-name %SA% --auth-mode login -o none || exit /b 1

(
echo resource_group_name  = "%RG%"
echo storage_account_name = "%SA%"
echo container_name       = "tfstate"
echo key                  = "complaints-copilot.tfstate"
echo use_azuread_auth     = true
) > backend.hcl
echo Wrote backend.hcl