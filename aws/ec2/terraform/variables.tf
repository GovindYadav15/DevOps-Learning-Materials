variable "region" {
  description = "AWS region to deploy into"
  type        = string
  default     = "us-east-1"
}

variable "endpoint_url" {
  description = "Optional AWS-compatible emulator endpoint; leave null for AWS"
  type        = string
  default     = null
}

variable "access_key" {
  description = "Optional AWS access key; otherwise use the standard AWS credential chain"
  type        = string
  default     = null
}

variable "secret_key" {
  description = "Optional AWS secret key; otherwise use the standard AWS credential chain"
  type        = string
  sensitive   = true
  default     = null
}

variable "name" {
  description = "Name prefix for the website resources"
  type        = string
  default     = "static-site"
}

variable "instance_type" {
  description = "EC2 instance type for the web server"
  type        = string
  default     = "t3.micro"
}

variable "site_source_dir" {
  description = "Website directory relative to this module; ../site resolves to aws/ec2/site"
  type        = string
  default     = "../site"
}

variable "ssh_key_name" {
  description = "Name of the EC2 key pair to create and attach to the web instance"
  type        = string
  default     = "static-site-ssh"
}

variable "ssh_public_key_path" {
  description = "Path to the local SSH public key; the matching private key must stay local"
  type        = string
  default     = "~/.ssh/static-site-ssh.pub"
}

variable "ssh_allowed_cidr" {
  description = "Single IPv4 address allowed to connect to SSH, in /32 CIDR notation"
  type        = string

  validation {
    condition     = can(cidrnetmask(var.ssh_allowed_cidr)) && try(split("/", var.ssh_allowed_cidr)[1] == "32", false)
    error_message = "ssh_allowed_cidr must be one IPv4 address with a /32 mask, such as 203.0.113.10/32."
  }
}
