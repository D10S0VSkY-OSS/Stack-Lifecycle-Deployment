output "url" {
  value = "https://${aws_cloudfront_distribution.this.domain_name}"
}

output "bucket_name" {
  description = "Upload the files of the site here"
  value       = aws_s3_bucket.this.bucket
}
