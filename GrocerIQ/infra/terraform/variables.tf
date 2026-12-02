variable "aws_region" { type = string, default = "ap-south-1" }
variable "service_name" { type = string, default = "groceriq-api" }
variable "image_tag" { type = string, default = "latest" }
variable "frontend_origin" {
  type        = string
  description = "Exact public Vercel origin, e.g. https://groceriq.vercel.app"
}
