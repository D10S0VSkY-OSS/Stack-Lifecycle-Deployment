resource "aws_s3_bucket" "logs" {
  bucket = "${var.bucket_prefix}-logs"
  tags   = { Team = var.team, ManagedBy = "sld-terragrunt" }
}

output "logs_bucket" {
  value = aws_s3_bucket.logs.bucket
}
