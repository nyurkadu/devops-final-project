# Деньги: останавливай кластер — команды

Все команды — PowerShell, из корня проекта `C:\Users\avila\devops\devops-final-project`.

## Короткий перерыв: остановить и запустить

Остановить:

```powershell
az aks stop --resource-group rg-finalproject-avi --name aks-finalproject-avi
```

Запустить:

```powershell
az aks start --resource-group rg-finalproject-avi --name aks-finalproject-avi
```

Проверить состояние (`Stopped` или `Running`):

```powershell
az aks show --resource-group rg-finalproject-avi --name aks-finalproject-avi --query powerState.code -o tsv
```

Посмотреть, что осталось в служебной группе AKS:

```powershell
az resource list --resource-group MC_rg-finalproject-avi_aks-finalproject-avi_eastus --query "[].{name:name, type:type}" -o table
```

## Перерыв на несколько дней и дольше: удалить кластер

Удалить (на вопрос ответить `yes`):

```powershell
$env:ARM_SUBSCRIPTION_ID = az account show --query id -o tsv
terraform -chdir=terraform destroy
```

Проверить, что ничего не осталось (вывод должен быть пустым):

```powershell
az group list --query "[?contains(name, 'finalproject-avi')].name" -o tsv
```

## Возвращение к работе после удаления

```powershell
$env:ARM_SUBSCRIPTION_ID = az account show --query id -o tsv
terraform -chdir=terraform apply
az aks get-credentials --resource-group rg-finalproject-avi --name aks-finalproject-avi --overwrite-existing
kubectl get nodes
```

После этого повторить установку из этапов 4–6, которые уже пройдены.

**Не удалять:** группу `rg-tfstate-avi` и storage account `tfstateavi31765` — там лежит state Terraform.
