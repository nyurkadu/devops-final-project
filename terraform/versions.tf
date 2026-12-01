terraform {
  required_version = ">= 1.5"

  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 4.0"
    }
  }

  # Remote state: the file lives in Azure Blob Storage, not in the repository
  backend "azurerm" {
    resource_group_name  = "rg-tfstate-avi"
    storage_account_name = "tfstateavi31765"
    container_name       = "tfstate"
    key                  = "final-project.tfstate"
  }
}

provider "azurerm" {
  features {}
  # The subscription ID is read from the ARM_SUBSCRIPTION_ID environment variable
}
