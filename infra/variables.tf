variable "region" {
  type    = string
  default = "ap-south-1"
}

variable "instance_type" {
  type    = string
  default = "t3.micro"
}

variable "allowed_ssh_cidr" {
  description = "Who may reach SSH. Narrow this to your own IP for anything real."
  type        = string
  default     = "0.0.0.0/0"
}

variable "public_key_path" {
  type    = string
  default = "~/.ssh/tf-lab.pub"
}
