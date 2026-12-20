variable "endpoint" {
  description = "Floci endpoint"
  type        = string
  default     = "http://192.168.88.10:4566"
}

variable "region" {
  type    = string
  default = "us-east-1"
}

variable "bucket_name" {
  type    = string
  default = "my-static-website"
}

variable "site_dir" {
  description = "Local folder with the website files, relative to this Terraform module"
  type        = string
  default     = "../site"
}