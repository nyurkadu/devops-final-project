variable "prefix" {
  description = "Name prefix for all resources (the subscription is shared with other students)"
  type        = string
  default     = "finalproject-avi"
}

variable "location" {
  description = "Azure region"
  type        = string
  default     = "eastus"
}

variable "node_size" {
  description = "VM size of the cluster node"
  type        = string
  default     = "Standard_B2as_v2"
}

